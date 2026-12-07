// Self-checking testbench for the output-stationary array.
// Each tile is C_tile = A (R x K) x B (K x C), streamed one k per cycle, tiles back to back.
// Results come out as R row vectors, bottom row first.
// Plusargs: +stress (random gaps and random K in [2R-1, 96]), +kmin (every K = 2R-1),
//           +seed=N, +vcd=<file>
`timescale 1ns/1ps
module tb;
    parameter int R = 16, C = 16, AW = 32;
    localparam int TILES = 6, MAXK = 96;

    logic clk = 0, rst = 1;
    always #0.5 clk = ~clk;

    logic             in_valid = 0, in_last = 0;
    logic [R*8-1:0]   a_vec = 0;
    logic [C*8-1:0]   b_vec = 0;
    logic             c_valid;
    logic [C*AW-1:0]  c_vec;

`ifdef GLS
    sa_os dut (.*);
`else
    sa_os #(.R(R), .C(C)) dut (.*);
`endif

    int unsigned seed = 1;
    bit stress;
    byte A [TILES][R][MAXK];
    byte B [TILES][MAXK][C];
    int  K [TILES];
    logic [C*AW-1:0] exp_q [$];
    int cyc = 0, first_in = -1, last_out = -1, got = 0, errors = 0, macs = 0, total = 0;
    bit done_in = 0;
    always @(posedge clk) cyc <= cyc + 1;

    function automatic logic [C*AW-1:0] golden(int t, int i);
        logic [C*AW-1:0] o;
        for (int j = 0; j < C; j++) begin
            int s;
            s = 0;
            for (int k = 0; k < K[t]; k++) s += int'(A[t][i][k]) * int'(B[t][k][j]);
            o[j*AW +: AW] = s;
        end
        return o;
    endfunction

    initial begin
        string vcd;
        void'($value$plusargs("seed=%d", seed));
        stress = $test$plusargs("stress");
        void'($urandom(seed));
        for (int t = 0; t < TILES; t++) begin
            K[t] = $test$plusargs("kmin") ? 2 * R - 1 : stress ? $urandom_range(2 * R - 1, MAXK) : 64;
            for (int i = 0; i < R; i++) for (int k = 0; k < K[t]; k++) A[t][i][k] = $urandom;
            for (int k = 0; k < K[t]; k++) for (int j = 0; j < C; j++) B[t][k][j] = $urandom;
        end
        // tile 0: extreme values (-128 * -128 summed K times)
        for (int i = 0; i < R; i++) for (int k = 0; k < K[0]; k++) A[0][i][k] = -128;
        for (int k = 0; k < K[0]; k++) for (int j = 0; j < C; j++) B[0][k][j] = (j % 2) ? -128 : 127;
        // expected rows, bottom row first
        for (int t = 0; t < TILES; t++)
            for (int i = 0; i < R; i++) begin
                exp_q.push_back(golden(t, R - 1 - i));
                total++;
            end
        if ($value$plusargs("vcd=%s", vcd)) begin
            $dumpfile(vcd);
            $dumpvars(0, dut);
        end
        repeat (4) @(negedge clk);
        rst = 0;
    end

    initial begin
        int t, k;
        t = 0; k = 0;
        wait (!rst); @(negedge clk);
        while (t < TILES) begin
            @(negedge clk);
            in_valid = 0; in_last = 0;
            if (!(stress && $urandom_range(0, 3) == 0)) begin
                if (first_in < 0) first_in = cyc;
                in_valid = 1;
                in_last  = (k == K[t] - 1);
                for (int i = 0; i < R; i++) a_vec[i*8 +: 8] = A[t][i][k];
                for (int j = 0; j < C; j++) b_vec[j*8 +: 8] = B[t][k][j];
                macs += R * C;
                if (++k == K[t]) begin k = 0; t++; end
            end
        end
        @(negedge clk) begin in_valid = 0; in_last = 0; end
        done_in = 1;
    end

    always @(negedge clk) if (!rst && c_valid) begin
        logic [C*AW-1:0] e;
        if (exp_q.size() == 0) begin
            errors++; $display("ERROR: unexpected output at cycle %0d", cyc);
        end else begin
            e = exp_q.pop_front();
            if (c_vec !== e) begin
                errors++;
                if (errors <= 5)
                    for (int j = 0; j < C; j++)
                        if (c_vec[j*AW +: AW] !== e[j*AW +: AW])
                            $display("ERROR row-out %0d lane %0d: got %0d exp %0d", got, j,
                                     $signed(c_vec[j*AW +: AW]), $signed(e[j*AW +: AW]));
            end
        end
        got++;
        last_out = cyc;
    end

    initial begin
        wait (done_in);
        begin
            int limit;
            limit = cyc + 20000;
            while (got < total && cyc < limit) @(negedge clk);
            if (got < total) $display("TIMEOUT: %0d of %0d outputs", got, total);
        end
        repeat (5) @(negedge clk);
        $display("OS %0dx%0d %s: %0d tiles, %0d row outputs, %0d MACs, %0d errors, %0d cycles in->last out, MAC utilisation %.1f%%",
                 R, C, stress ? "STRESS" : "FULL-RATE", TILES, got, macs, errors,
                 last_out - first_in + 1, 100.0 * macs / (R * C * (last_out - first_in + 1)));
        if (errors == 0 && got == total) $display("PASS");
        else $display("FAIL");
        $finish;
    end
`ifdef PROBE
    `include "probe.svh"
`endif
endmodule
