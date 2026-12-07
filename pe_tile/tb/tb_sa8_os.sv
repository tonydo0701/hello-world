// Self-checking testbench for the abutted 8x8 OS array. Drives skewed A (with valid
// and last) on the west and skewed B on the north. After an idle flush, one 'last'
// beat clears every accumulator; its R results per column are discarded. Each column
// must then deliver rows 0..R-1 of every tile, in order, on its result stream.
// Plusargs: +stress (random K in [R+1, 48] and random gaps), +kmin (K = R+1), +seed, +vcd
`timescale 1ns/1ps
module tb;
    localparam int R = 8, C = 8, AW = 32, TILES = 6, MAXE = 4000;
    logic clk = 0;
    always #0.5 clk = ~clk;
    logic [R*8-1:0]  a_w = 0;  logic [R-1:0] av_w = 0, al_w = 0;
    logic [C*8-1:0]  b_n = 0;  logic [C*AW-1:0] q_n = 0; logic [C-1:0] qv_n = 0;
    wire  [C*AW-1:0] q_s;      wire  [C-1:0] qv_s;
    sa8_os dut (.*);
    int unsigned seed = 1; bit stress;
    logic [7:0] a_s [MAXE][R]; bit a_v [MAXE][R]; bit a_l [MAXE][R];
    logic [7:0] b_s [MAXE][C];
    logic [AW-1:0] expq [C][512]; int qh [C], qt [C];
    int edge_n = 0, errors = 0, got = 0, total = 0, macs = 0, first_e = -1, last_out = 0, skip [C];
    always @(posedge clk) edge_n <= edge_n + 1;

    initial begin
        string vcd;
        int tS, K;
        byte A [R][64]; byte B [64][C];
        void'($value$plusargs("seed=%d", seed));
        stress = $test$plusargs("stress");
        void'($urandom(seed));
        foreach (a_v[e, r]) begin a_v[e][r] = 0; a_l[e][r] = 0; a_s[e][r] = 0; end
        foreach (b_s[e, c]) b_s[e][c] = 0;
        for (int c = 0; c < C; c++) begin skip[c] = R; qh[c] = 0; qt[c] = 0; end  // flush results
        tS = R + C + 4;
        for (int r = 0; r < R; r++) begin a_v[tS + r][r] = 1; a_l[tS + r][r] = 1; end   // flush beat
        tS += 1;
        for (int t = 0; t < TILES; t++) begin
            K = $test$plusargs("kmin") ? R + 1 : stress ? $urandom_range(R + 1, 48) : 64;
            for (int r = 0; r < R; r++) for (int k = 0; k < K; k++) A[r][k] = (t == 0) ? -128 : $urandom;
            for (int k = 0; k < K; k++) for (int c = 0; c < C; c++) B[k][c] = (t == 0) ? ((c % 2) ? -128 : 127) : $urandom;
            for (int k = 0; k < K; k++) begin
                if (stress && $urandom_range(0, 3) == 0) tS++;    // a gap beat
                if (first_e < 0) first_e = tS;
                for (int r = 0; r < R; r++) begin
                    a_v[tS + r][r] = 1; a_l[tS + r][r] = (k == K - 1); a_s[tS + r][r] = A[r][k];
                end
                for (int c = 0; c < C; c++) b_s[tS + c][c] = B[k][c];
                macs += R * C;
                tS++;
            end
            for (int c = 0; c < C; c++)
                for (int r = 0; r < R; r++) begin
                    int s; s = 0;
                    for (int k = 0; k < K; k++) s += int'(A[r][k]) * int'(B[k][c]);
                    expq[c][qt[c]] = s; qt[c]++; total++;
                end
        end
        if ($value$plusargs("vcd=%s", vcd)) begin $dumpfile(vcd); $dumpvars(0, dut); end
    end
    always @(negedge clk) begin
        int e; e = edge_n + 1;
        for (int r = 0; r < R; r++) begin
            a_w[r*8 +: 8] = a_s[e][r]; av_w[r] = a_v[e][r]; al_w[r] = a_l[e][r];
        end
        for (int c = 0; c < C; c++) b_n[c*8 +: 8] = b_s[e][c];
    end
    always @(negedge clk) begin
        for (int c = 0; c < C; c++) if (qv_s[c] === 1'b1) begin
            if (skip[c] > 0) skip[c]--;
            else if (qh[c] == qt[c]) begin errors++; $display("ERROR extra output col %0d", c); end
            else begin
                logic [AW-1:0] x; x = expq[c][qh[c]]; qh[c]++; got++; last_out = edge_n;
                if (q_s[c*AW +: AW] !== x) begin
                    errors++;
                    if (errors <= 5) $display("ERROR edge %0d col %0d: got %0d exp %0d", edge_n, c,
                                              $signed(q_s[c*AW +: AW]), $signed(x));
                end
            end
        end else if (qv_s[c] !== 1'b0 && edge_n > 3 * (R + C)) begin
            errors++; if (errors <= 5) $display("ERROR edge %0d col %0d: qv is X", edge_n, c);
        end
        if (total > 0 && got == total && edge_n == last_out + 4 || edge_n == MAXE - 10) begin
            $display("OS 8x8 tiles %s: %0d results of %0d, %0d errors, %0d MACs in %0d cycles, utilisation %.1f%%",
                     $test$plusargs("kmin") ? "K-MIN" : stress ? "STRESS" : "FULL-RATE", got, total, errors, macs,
                     last_out - first_e + 1, 100.0 * macs / (R * C * (last_out - first_e + 1)));
            if (errors == 0 && got == total) $display("PASS"); else $display("FAIL");
            $finish;
        end
    end
endmodule
