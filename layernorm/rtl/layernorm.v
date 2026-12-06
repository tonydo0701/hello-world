// Integer LayerNorm unit, bit-exact with gateformer/int_ops.py:
//   out = requant( i_layernorm(x, gamma, beta), M, SH )
// for rows of D int8 values, LANES values per beat.
//
// Math (per row; x int8, c = D*x - S):
//   S   = sum(x),  Q = sum(x^2)
//   var = sum(c^2)/D = D*Q - S*S          (exact identity, so one pass suffices)
//   den = max(isqrt(var), 1)              (bit-serial, 15 cycles)
//   r   = floor(2^30 / den)               (bit-serial, 31 cycles)
//   y   = (c * r) >>> 23                  (normalised x, scale 2^-7)
//   t   = y * gamma + beta
//   out = clip8((t * M + 2^(SH-1)) >>> SH)
//
// Two row buffers: the next row loads while the current row is processed.
// Streams use valid/ready; out_last marks the final beat of each row.
// Width parameters below are sized for D = 192 (see README).
`timescale 1ns/1ps
module layernorm #(
    parameter D     = 192,
    parameter LANES = 4,
    parameter B_W   = 24,              // beta width (signed)
    parameter NB    = D / LANES,       // beats per row
    parameter AW    = $clog2(D / LANES)
) (
    input  wire                  clk,
    input  wire                  rst,
    // configuration: gamma/beta per beat, requantisation constants
    input  wire                  cfg_we,
    input  wire [AW-1:0]         cfg_addr,
    input  wire [LANES*8-1:0]    cfg_g,
    input  wire [LANES*B_W-1:0]  cfg_b,
    input  wire [14:0]           cfg_m,     // 15-bit multiplier
    input  wire [5:0]            cfg_sh,    // right shift, 1..40
    // input stream (int8 lanes, lane 0 in the LSBs)
    input  wire                  in_valid,
    output wire                  in_ready,
    input  wire [LANES*8-1:0]    in_data,
    // output stream (int8 lanes)
    output wire                  out_valid,
    input  wire                  out_ready,
    output wire [LANES*8-1:0]    out_data,
    output wire                  out_last
);
    localparam S_W = 16, Q_W = 22, V_W = 30, R_W = 31, C_W = 17, Y_W = 16, T_W = 26, U_W = 48;

    // ------------------------------------------------------------ parameters
    reg [LANES*8-1:0]   g_mem [0:NB-1];
    reg [LANES*B_W-1:0] b_mem [0:NB-1];
    always @(posedge clk)
        if (cfg_we) begin
            g_mem[cfg_addr] <= cfg_g;
            b_mem[cfg_addr] <= cfg_b;
        end

    // ------------------------------------------------------------ writer: load + accumulate
    reg [LANES*8-1:0] buf0 [0:NB-1];
    reg [LANES*8-1:0] buf1 [0:NB-1];
    reg               wsel, full0, full1;
    reg [AW-1:0]      wcnt;
    reg signed [S_W-1:0] acc_s, s0, s1;
    reg        [Q_W-1:0] acc_q, q0, q1;

    // per-beat sum and sum of squares (continuous assignments, so every simulator
    // evaluates them at time 0; an always @* block would not run until in_data changes)
    function signed [S_W-1:0] beat_sum(input [LANES*8-1:0] v);
        integer i;
        begin
            beat_sum = 0;
            for (i = 0; i < LANES; i = i + 1)
                beat_sum = beat_sum + $signed(v[i*8 +: 8]);
        end
    endfunction
    function [Q_W-1:0] beat_sq(input [LANES*8-1:0] v);
        integer i;
        reg signed [15:0] sq;
        begin
            beat_sq = 0;
            for (i = 0; i < LANES; i = i + 1) begin
                sq = $signed(v[i*8 +: 8]) * $signed(v[i*8 +: 8]);    // signed 16-bit square
                beat_sq = beat_sq + {6'd0, sq};
            end
        end
    endfunction
    wire signed [S_W-1:0] lane_s = beat_sum(in_data);
    wire        [Q_W-1:0] lane_q = beat_sq(in_data);

    assign in_ready = ~rst & ~(wsel ? full1 : full0);
    wire in_fire = in_valid & in_ready;

    // reader handshake (declared here, driven below)
    reg  rsel;
    wire release_row;

    always @(posedge clk) begin
        if (in_fire) begin
            if (wsel) buf1[wcnt] <= in_data;
            else      buf0[wcnt] <= in_data;
        end
    end

    // Lane sums are registered first (pv/ps/pq) and accumulated one cycle later, so
    // the squares and the accumulate are in different cycles. The row's full flag is set
    // one cycle after its last beat; the writer has moved on to the other buffer by then.
    reg                  pv, plast, psel;
    reg signed [S_W-1:0] ps;
    reg        [Q_W-1:0] pq;
    always @(posedge clk) begin
        if (rst) begin
            wsel <= 1'b0; wcnt <= 0; acc_s <= 0; acc_q <= 0;
            full0 <= 1'b0; full1 <= 1'b0;
            s0 <= 0; s1 <= 0; q0 <= 0; q1 <= 0;
            pv <= 1'b0; plast <= 1'b0; psel <= 1'b0; ps <= 0; pq <= 0;
        end else begin
            if (release_row) begin
                if (rsel) full1 <= 1'b0; else full0 <= 1'b0;
            end
            pv <= in_fire;
            if (in_fire) begin
                ps <= lane_s; pq <= lane_q; plast <= (wcnt == NB - 1); psel <= wsel;
                if (wcnt == NB - 1) begin wsel <= ~wsel; wcnt <= 0; end
                else                       wcnt <= wcnt + 1'b1;
            end
            if (pv) begin
                if (plast) begin
                    if (psel) begin full1 <= 1'b1; s1 <= acc_s + ps; q1 <= acc_q + pq; end
                    else      begin full0 <= 1'b1; s0 <= acc_s + ps; q0 <= acc_q + pq; end
                    acc_s <= 0; acc_q <= 0;
                end else begin
                    acc_s <= acc_s + ps; acc_q <= acc_q + pq;
                end
            end
        end
    end

    // ------------------------------------------------------------ reader: statistics FSM
    localparam ST_IDLE = 3'd0, ST_VAR = 3'd1, ST_SQRT = 3'd2, ST_DIV = 3'd3, ST_OUT = 3'd4, ST_VAR2 = 3'd5;
    reg [2:0]            state;
    reg signed [S_W-1:0] rs;            // row sum for the row being processed
    reg        [Q_W-1:0] rq;
    reg        [V_W-1:0] sq_n;          // radicand, consumed 2 bits per cycle
    reg        [17:0]    sq_rem;
    reg        [14:0]    root;
    reg        [15:0]    dv_rem;
    reg        [R_W-1:0] recip;         // r = floor(2^30 / den)
    reg        [14:0]    den;
    reg        [4:0]     it;
    reg        [AW-1:0]  rcnt;

    wire en;                             // output pipeline advance (defined below)
    wire issue = (state == ST_OUT) & en;
    assign release_row = issue & (rcnt == NB - 1);

    reg  [33:0] qd, ss;                  // D*Q and S*S, registered (variance takes 2 cycles)
    wire [33:0] var_full = qd - ss;
    wire [17:0] sq_rem_n  = {sq_rem[15:0], sq_n[V_W-1 -: 2]};
    wire [17:0] sq_trial  = {1'b0, root, 2'b01};
    wire        sq_ge     = sq_rem_n >= sq_trial;
    wire [15:0] dv_rem_n  = {dv_rem[14:0], (it == 5'd30)};   // numerator 2^30: single 1 at bit 30
    wire        dv_ge     = dv_rem_n >= {1'b0, den};

    always @(posedge clk) begin
        if (rst) begin
            state <= ST_IDLE; rsel <= 1'b0; rcnt <= 0;
        end else begin
            case (state)
                ST_IDLE: if (rsel ? full1 : full0) begin
                    rs <= rsel ? s1 : s0;
                    rq <= rsel ? q1 : q0;
                    state <= ST_VAR;
                end
                ST_VAR: begin
                    qd <= rq * D;
                    ss <= rs * rs;                     // signed square, always >= 0
                    state <= ST_VAR2;
                end
                ST_VAR2: begin
                    sq_n <= var_full[V_W-1:0];
                    sq_rem <= 0; root <= 0; it <= 5'd14;
                    state <= ST_SQRT;
                end
                ST_SQRT: begin
                    sq_n   <= sq_n << 2;
                    sq_rem <= sq_ge ? sq_rem_n - sq_trial : sq_rem_n;
                    root   <= {root[13:0], sq_ge};
                    if (it == 0) begin
                        state <= ST_DIV;
                        den   <= ({root[13:0], sq_ge} == 0) ? 15'd1 : {root[13:0], sq_ge};
                        it    <= 5'd30;
                        dv_rem <= 0;
                        recip <= 0;
                    end else it <= it - 1'b1;
                end
                ST_DIV: begin
                    dv_rem <= dv_ge ? dv_rem_n - {1'b0, den} : dv_rem_n;
                    recip  <= {recip[R_W-2:0], dv_ge};
                    if (it == 0) begin
                        state <= ST_OUT;
                        rcnt  <= 0;
                    end else it <= it - 1'b1;
                end
                ST_OUT: if (issue) begin
                    if (rcnt == NB - 1) begin
                        state <= ST_IDLE;
                        rsel  <= ~rsel;
                    end
                    rcnt <= rcnt + 1'b1;
                end
                default: state <= ST_IDLE;
            endcase
        end
    end

    // ------------------------------------------------------------ output pipeline (6 stages)
    reg v1, v2, v3, v4, v5, v6;
    reg l1, l2, l3, l4, l5, l6;
    reg signed [C_W-1:0] c1 [0:LANES-1];
    reg signed [Y_W-1:0] y2 [0:LANES-1];
    reg signed [T_W-1:0] t3 [0:LANES-1];
    reg signed [U_W-1:0] p4 [0:LANES-1];
    reg signed [U_W-1:0] u5 [0:LANES-1];
    reg        [7:0]     o6 [0:LANES-1];
    reg        [R_W-1:0] r1;
    reg [LANES*8-1:0]    g1, g2;
    reg [LANES*B_W-1:0]  b1, b2;
    reg [5:0]            sh4, sh5;

    assign en = ~v6 | out_ready;

    wire [LANES*8-1:0] xrow = rsel ? buf1[rcnt] : buf0[rcnt];
    wire signed [15:0] m_s  = $signed({1'b0, cfg_m});
    integer k;
    reg signed [48:0] prod;
    always @(posedge clk) begin
        if (rst) begin
            v1 <= 0; v2 <= 0; v3 <= 0; v4 <= 0; v5 <= 0; v6 <= 0;
        end else if (en) begin
            // P1: c = D*x - S, fetch gamma/beta, carry r
            v1 <= issue; l1 <= (rcnt == NB - 1);
            r1 <= recip; g1 <= g_mem[rcnt]; b1 <= b_mem[rcnt];
            for (k = 0; k < LANES; k = k + 1)
                c1[k] <= $signed(xrow[k*8 +: 8]) * D - rs;
            // P2: y = (c * r) >>> 23
            v2 <= v1; l2 <= l1; g2 <= g1; b2 <= b1;
            for (k = 0; k < LANES; k = k + 1) begin
                prod = c1[k] * $signed({1'b0, r1});      // 49-bit context
                y2[k] <= prod >>> 23;
            end
            // P3: t = y * gamma + beta
            v3 <= v2; l3 <= l2;
            for (k = 0; k < LANES; k = k + 1)
                t3[k] <= y2[k] * $signed(g2[k*8 +: 8]) + $signed(b2[k*B_W +: B_W]);
            // P4: p = t * M
            v4 <= v3; l4 <= l3; sh4 <= cfg_sh;
            for (k = 0; k < LANES; k = k + 1)
                p4[k] <= t3[k] * m_s;
            // P5: u = p + 2^(SH-1)
            v5 <= v4; l5 <= l4; sh5 <= sh4;
            for (k = 0; k < LANES; k = k + 1)
                u5[k] <= p4[k] + ($signed({{(U_W-1){1'b0}}, 1'b1}) <<< (sh4 - 1'b1));
            // P6: shift and clip to int8
            v6 <= v5; l6 <= l5;
            for (k = 0; k < LANES; k = k + 1)
                o6[k] <= sat8(u5[k] >>> sh5);
        end
    end

    function [7:0] sat8(input signed [U_W-1:0] v);
        sat8 = (v > 127) ? 8'sd127 : (v < -128) ? -8'sd128 : v[7:0];
    endfunction

    assign out_valid = v6;
    assign out_last  = l6;
    genvar gk;
    generate
        for (gk = 0; gk < LANES; gk = gk + 1) begin : g_out
            assign out_data[gk*8 +: 8] = o6[gk];
        end
    endgenerate
endmodule
