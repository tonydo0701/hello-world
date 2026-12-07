// Self-checking testbench for the abutted 8x8 WS array (IS with +define+IS: same
// hardware, operands renamed). Drives the array edges exactly as the outside block
// would: skewed activations on the west, weight bursts ("first one wins") and p = 0 on
// the north; checks every column's partial sum on the south at its exact cycle.
// Plusargs: +stress (random tile lengths and gaps), +seed=N, +vcd=<file>
`timescale 1ns/1ps
module tb;
    localparam int R = 8, C = 8, PW = 19, TILES = 6;
    logic clk = 0;
    always #0.5 clk = ~clk;
    logic [R*8-1:0]  a_w = 0;  logic [R-1:0] ab_w = 0;
    logic [C*8-1:0]  w_n = 0;  logic [C-1:0] ld_n = 0, lb_n = 0;
    logic [C*PW-1:0] p_n = 0;  wire  [C*PW-1:0] p_s;
`ifdef IS
    sa8_is dut (.clk, .a_w, .ab_w, .w_n, .ld_n, .lb_n, .p_n, .p_s);
    localparam string NAME = "IS";
`else
    sa8_ws dut (.clk, .a_w, .ab_w, .w_n, .ld_n, .lb_n, .p_n, .p_s);
    localparam string NAME = "WS";
`endif
    int unsigned seed = 1; bit stress;
    // schedule, indexed by clock edge number
    localparam int MAXE = 4000;
    logic [7:0] a_s [MAXE][R];  bit a_v [MAXE][R];  bit a_b [MAXE][R];
    logic [7:0] w_s [MAXE][C];  bit w_v [MAXE];     bit w_b [MAXE];
    logic [PW-1:0] exp_p [MAXE][C]; bit exp_v [MAXE][C];
    int edge_n = 0, errors = 0, checked = 0, total = 0, macs = 0, first_e = -1, last_e = 0;
    always @(posedge clk) edge_n <= edge_n + 1;

    initial begin
        string vcd;
        byte W [R][C]; byte A [R];
        int tA, L, M, prev_tA, prev2_end;
        void'($value$plusargs("seed=%d", seed));
        stress = $test$plusargs("stress");
        void'($urandom(seed));
        foreach (a_v[e, r]) a_v[e][r] = 0;
        foreach (exp_v[e, c]) exp_v[e][c] = 0;
        foreach (w_v[e]) w_v[e] = 0;
        tA = 2 * R + C + 4;                       // leave R+ idle edges to flush ld/got
        prev_tA = -1000;
        for (int t = 0; t < TILES; t++) begin
            M = stress ? $urandom_range(R + C, 72) : 64;
            if (stress) tA += $urandom_range(0, 6);
            L = tA - R - 1;                       // row r is loaded at edge L + 2r
            for (int r = 0; r < R; r++) for (int c = 0; c < C; c++) W[r][c] = (t == 0) ? -128 : $urandom;
            for (int r = 0; r < R; r++) begin     // burst: top row's weight first
                w_v[L + r] = 1; w_b[L + r] = t % 2;
                for (int c = 0; c < C; c++) w_s[L + r][c] = W[r][c];
            end
            for (int m = 0; m < M; m++) begin
                for (int r = 0; r < R; r++) begin
                    A[r] = (t == 0 && m < 2) ? (m ? 127 : -128) : $urandom;
                    a_v[tA + m + r][r] = 1; a_b[tA + m + r][r] = t % 2; a_s[tA + m + r][r] = A[r];
                end
                for (int c = 0; c < C; c++) begin
                    int s; s = 0;
                    for (int r = 0; r < R; r++) s += int'(A[r]) * int'(W[r][c]);
                    exp_p[tA + m + R - 1 + c][c] = s; exp_v[tA + m + R - 1 + c][c] = 1;
                    total++;
                end
                macs += R * C;
                if (first_e < 0) first_e = tA;
                last_e = tA + m + R - 1 + C - 1;
            end
            tA += M;
        end
        if ($value$plusargs("vcd=%s", vcd)) begin $dumpfile(vcd); $dumpvars(0, dut); end
    end
    // drive the inputs for the next edge
    always @(negedge clk) begin
        int e; e = edge_n + 1;
        for (int r = 0; r < R; r++) begin
            a_w[r*8 +: 8] = a_v[e][r] ? a_s[e][r] : 8'h00;
            ab_w[r]       = a_v[e][r] ? a_b[e][r] : 1'b0;
        end
        for (int c = 0; c < C; c++) begin
            w_n[c*8 +: 8] = w_v[e] ? w_s[e][c] : 8'h00;
            ld_n[c] = w_v[e]; lb_n[c] = w_v[e] ? w_b[e] : 1'b0;
        end
    end
    // check the outputs of the edge just taken
    always @(negedge clk) begin
        for (int c = 0; c < C; c++) if (exp_v[edge_n][c]) begin
            checked++;
            if (p_s[c*PW +: PW] !== exp_p[edge_n][c]) begin
                errors++;
                if (errors <= 5) $display("ERROR edge %0d col %0d: got %0d exp %0d", edge_n, c,
                                          $signed(p_s[c*PW +: PW]), $signed(exp_p[edge_n][c]));
            end
        end
        if (edge_n == last_e + 4 && last_e > 0) begin
            $display("%s 8x8 tiles %s: %0d outputs checked of %0d, %0d errors, %0d MACs in %0d cycles, utilisation %.1f%%",
                     NAME, stress ? "STRESS" : "FULL-RATE", checked, total, errors, macs,
                     last_e - first_e + 1, 100.0 * macs / (R * C * (last_e - first_e + 1)));
            if (errors == 0 && checked == total) $display("PASS"); else $display("FAIL");
            $finish;
        end
    end
endmodule
