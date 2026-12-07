// Output-stationary (OS) systolic array, R x C PEs, signed INT8 operands.
//
// Computes one R x C tile of C = A x B with any reduction length K >= 2R-1.
//   * Each PE owns one output C[i][j] and accumulates it in place (AW bits).
//     Inputs move right, weights move down.
//   * Stream: per cycle, a column of A (a_vec lane i = A[i][k]) and a row of B
//     (b_vec lane j = B[k][j]); in_last marks k = K-1. Tiles follow back to back.
//   * Drain (double-buffered): when in_last reaches a PE it copies the finished sum into
//     its output register and restarts accumulating, so the next tile computes while
//     this one drains. The output registers of each column form a shift chain toward
//     the bottom edge; column j drains j cycles after column 0.
//   * Output: R consecutive cycles of one C row each, bottom row first
//     (C[R-1][:], ..., C[0][:]); the first row appears R+C cycles after in_last (inputs are registered).
// The drain needs in_last flags at least 2R-1 cycles apart (K >= 2R-1 without gaps).
`timescale 1ns/1ps
module sa_os #(
    parameter R  = 16,
    parameter C  = 16,
    parameter AW = 32                // accumulator / output width
) (
    input  wire              clk,
    input  wire              rst,
    input  wire              in_valid,
    input  wire              in_last,
    input  wire [R*8-1:0]    a_vec,
    input  wire [C*8-1:0]    b_vec,
    output wire              c_valid,
    output wire [C*AW-1:0]   c_vec
);
    genvar r, c;

    // ---- input registers: every path inside the array is register to register
    reg             iv_q, il_q;
    reg [R*8-1:0]   a_q;
    reg [C*8-1:0]   b_q;
    always @(posedge clk) begin
        if (rst) begin iv_q <= 1'b0; il_q <= 1'b0; end
        else     begin iv_q <= in_valid; il_q <= in_last; end
        a_q <= a_vec; b_q <= b_vec;
    end

    // Flat packed links (some tools mishandle 2-D unpacked wire arrays):
    //   ah : {valid, last, A value} moving right, R x (C+1) taps x 10 bits
    //   bv : B value moving down, (R+1) x C x 8;  ov : output drain chain, (R+1) x C x AW
    // (split_var: lets Verilator schedule each slice on its own; other tools ignore it)
    wire [R*(C+1)*10-1:0] ah /* verilator split_var */;
    wire [(R+1)*C*8-1:0]  bv /* verilator split_var */;
    wire [(R+1)*C*AW-1:0] ov /* verilator split_var */;
    wire [C-1:0]          sh /* verilator split_var */;   // per-column drain shift enable
    `define AH(r, c) ah[((r)*(C+1)+(c))*10 +: 10]
    `define BV(r, c) bv[((r)*C+(c))*8      +: 8]
    `define OV(r, c) ov[((r)*C+(c))*AW     +: AW]

    // ---- skew: row i of A (with flags) delayed i, column j of B delayed j
    generate
        for (r = 0; r < R; r = r + 1) begin : g_askew
            wire [9:0] in = {iv_q, iv_q & il_q, a_q[r*8 +: 8]};
            if (r == 0) begin : g0
                assign `AH(0, 0) = in;
            end else begin : gn
                reg [10*r-1:0] sr;
                always @(posedge clk)
                    if (rst) sr <= 0;
                    else     sr <= {sr, in};
                assign `AH(r, 0) = sr[10*r-1 -: 10];
            end
        end
        for (c = 0; c < C; c = c + 1) begin : g_bskew
            if (c == 0) begin : g0
                assign `BV(0, 0) = b_q[7:0];
            end else begin : gn
                reg [8*c-1:0] sr;
                always @(posedge clk) sr <= {sr, b_q[c*8 +: 8]};
                assign `BV(0, c) = sr[8*c-1 -: 8];
            end
        end
    endgenerate

    // ---- drain control: column 0 shifts R-1 times starting R cycles after in_last
    //      (the cycle after the bottom-left PE captured); column j follows j cycles later
    reg  [R-1:0]       lsr;
    reg  [$clog2(R):0] cnt;
    always @(posedge clk)
        if (rst) lsr <= 0;
        else     lsr <= {lsr[R-2:0], iv_q & il_q};
    wire ds0 = lsr[R-1];
    always @(posedge clk)
        if (rst)           cnt <= 0;
        else if (ds0)      cnt <= R - 1;
        else if (cnt != 0) cnt <= cnt - 1'b1;
    wire ov0 = ds0 | (cnt != 0);         // column-0 bottom holds a result (R cycles)
    assign sh[0] = ds0 | (cnt > 1);      // column 0 shifts (R-1 cycles)
    generate
        for (c = 1; c < C; c = c + 1) begin : g_sh
            reg s;
            always @(posedge clk) if (rst) s <= 1'b0; else s <= sh[c-1];
            assign sh[c] = s;
        end
    endgenerate

    // ---- PE grid
    generate
        for (c = 0; c < C; c = c + 1) begin : g_top
            assign `OV(0, c) = {AW{1'b0}};
        end
        for (r = 0; r < R; r = r + 1) begin : g_row
            for (c = 0; c < C; c = c + 1) begin : g_col
                wire       [9:0]    ai = `AH(r, c);
                wire       [7:0]    bi = `BV(r, c);
                wire                vi = ai[9], li = ai[8];
                reg        [9:0]    a;
                reg        [7:0]    b;
                reg signed [AW-1:0] acc, o;
                wire signed [AW-1:0] sum = acc + $signed(ai[7:0]) * $signed(bi);
                always @(posedge clk) begin
                    b <= bi;
                    if (rst) begin
                        a <= 10'd0; acc <= 0;
                    end else begin
                        a <= ai;
                        if (vi) acc <= li ? {AW{1'b0}} : sum;
                    end
                    if (vi & li)   o <= sum;              // capture the finished sum
                    else if (sh[c]) o <= `OV(r, c);       // drain toward the bottom
                end
                assign `AH(r, c+1) = a;
                assign `BV(r+1, c) = b;
                assign `OV(r+1, c) = o;
            end
        end
    endgenerate

    // ---- output deskew: column j is j cycles behind column 0; delay it C-1-j
    generate
        for (c = 0; c < C; c = c + 1) begin : g_desk
            if (c == C - 1) begin : glast
                assign c_vec[c*AW +: AW] = `OV(R, c);
            end else begin : gd
                reg [AW*(C-1-c)-1:0] sr;
                always @(posedge clk) sr <= {sr, `OV(R, c)};
                assign c_vec[c*AW +: AW] = sr[AW*(C-1-c)-1 -: AW];
            end
        end
    endgenerate
    `undef AH
    `undef BV
    `undef OV

    // valid follows column 0 by the deskew delay (C-1 cycles)
    reg [C-1:0] vsr;
    always @(posedge clk)
        if (rst) vsr <= 0;
        else     vsr <= {vsr[C-2:0], ov0};
    assign c_valid = (C == 1) ? ov0 : vsr[C-2];
endmodule
