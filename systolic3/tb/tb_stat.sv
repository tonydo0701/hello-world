// Self-checking testbench for the weight-stationary (default) and input-stationary
// (+define+IS) arrays. Both compute out[c] = sum_k v[k] * S[k][c] for a stationary
// matrix S and a stream of vectors v:
//   WS: S = weight tile B,                v = row of A,      out = row of C
//   IS: S[k][m] = A[m][k] (input tile),   v = column of B,   out = column of C
// Tiles alternate banks; the next tile is loaded while the current one streams.
// Plusargs: +stress (random input gaps), +seed=N, +vcd=<file>
`timescale 1ns/1ps
module tb;
    parameter int R = 16, C = 16, OW = 32;
    localparam int TILES = 6, MAXM = 96;

    logic clk = 0, rst = 1;
    always #0.5 clk = ~clk;               // 1 GHz

    logic             s_load = 0, s_bank = 0;
    logic [C*8-1:0]   s_row = 0;
    logic             m_valid = 0, m_bank = 0;
    logic [R*8-1:0]   m_vec = 0;
    logic             c_valid;
    logic [C*OW-1:0]  c_vec;

`ifdef GLS
  `define PARAMS
`else
  `define PARAMS #(.R(R), .C(C))
`endif
`ifdef IS
    sa_is `PARAMS dut (.clk, .rst, .x_load(s_load), .x_bank(s_bank), .x_row(s_row),
                       .b_valid(m_valid), .b_bank(m_bank), .b_vec(m_vec), .c_valid, .c_vec);
    localparam string NAME = "IS";
`else
    sa_ws `PARAMS dut (.clk, .rst, .w_load(s_load), .w_bank(s_bank), .w_row(s_row),
                       .a_valid(m_valid), .a_bank(m_bank), .a_vec(m_vec), .c_valid, .c_vec);
    localparam string NAME = "WS";
`endif

    int unsigned seed = 1;
    bit stress;
    byte S [TILES][R][C];
    byte V [TILES][MAXM][R];
    int  M [TILES];
    logic [C*OW-1:0] exp_q [$];

    int cyc = 0, first_in = -1, last_out = -1, got = 0, errors = 0, macs = 0;
    int start_cyc [TILES];
    int ready_cyc [TILES];
    bit started   [TILES];
    always @(posedge clk) cyc <= cyc + 1;

    function automatic logic [C*OW-1:0] golden(int t, int m);
        logic [C*OW-1:0] o;
        for (int c = 0; c < C; c++) begin
            int s;
            s = 0;
            for (int k = 0; k < R; k++) s += int'(V[t][m][k]) * int'(S[t][k][c]);
            o[c*OW +: OW] = s;
        end
        return o;
    endfunction

    initial begin
        string vcd;
        void'($value$plusargs("seed=%d", seed));
        stress = $test$plusargs("stress");
        void'($urandom(seed));
        for (int t = 0; t < TILES; t++) begin
            M[t] = stress ? $urandom_range(R + C, MAXM) : 64;
            for (int k = 0; k < R; k++) for (int c = 0; c < C; c++) S[t][k][c] = $urandom;
            for (int m = 0; m < M[t]; m++) for (int k = 0; k < R; k++) V[t][m][k] = $urandom;
            started[t] = 0; ready_cyc[t] = 1 << 30;
        end
        // corner values in tile 0: all -128 / 127 extremes
        for (int k = 0; k < R; k++) for (int c = 0; c < C; c++) S[0][k][c] = -128;
        for (int k = 0; k < R; k++) V[0][0][k] = -128;
        for (int k = 0; k < R; k++) V[0][1][k] = 127;
        if ($value$plusargs("vcd=%s", vcd)) begin
            $dumpfile(vcd);
            $dumpvars(0, dut);
        end
        repeat (4) @(negedge clk);
        rst = 0;
    end

    // loader: tile t goes into bank t%2 once the rows of tile t-2 (same bank) are gone
    initial begin
        int lt, k;
        lt = 0; k = R - 1;
        wait (!rst); @(negedge clk);
        while (lt < TILES) begin
            @(negedge clk);
            s_load = 0;
            if (lt == 0 || (started[lt-1] && cyc >= start_cyc[lt-1] + R + C - 1)) begin
                s_load = 1; s_bank = lt[0];
                for (int c = 0; c < C; c++) s_row[c*8 +: 8] = S[lt][k][c];
                if (k == 0) begin ready_cyc[lt] = cyc + 1; k = R - 1; lt++; end
                else k--;
            end
        end
        @(negedge clk) s_load = 0;
    end

    // streamer
    initial begin
        int t, m;
        t = 0; m = 0;
        wait (!rst); @(negedge clk);
        while (t < TILES) begin
            @(negedge clk);
            m_valid = 0;
            if (cyc >= ready_cyc[t] && !(stress && $urandom_range(0, 3) == 0)) begin
                if (m == 0) begin start_cyc[t] = cyc; started[t] = 1; end
                if (first_in < 0) first_in = cyc;
                m_valid = 1; m_bank = t[0];
                for (int k = 0; k < R; k++) m_vec[k*8 +: 8] = V[t][m][k];
                exp_q.push_back(golden(t, m));
                macs += R * C;
                if (++m == M[t]) begin m = 0; t++; end
            end
        end
        @(negedge clk) m_valid = 0;
    end

    // checker (samples away from the clock edge, so it also works on the netlist)
    always @(negedge clk) if (!rst && c_valid) begin
        logic [C*OW-1:0] e;
        if (exp_q.size() == 0) begin
            errors++; $display("ERROR: unexpected output at cycle %0d", cyc);
        end else begin
            e = exp_q.pop_front();
            if (c_vec !== e) begin
                errors++;
                if (errors <= 5)
                    for (int c = 0; c < C; c++)
                        if (c_vec[c*OW +: OW] !== e[c*OW +: OW])
                            $display("ERROR out %0d lane %0d: got %0d exp %0d", got, c,
                                     $signed(c_vec[c*OW +: OW]), $signed(e[c*OW +: OW]));
            end
        end
        got++;
        last_out = cyc;
    end

    initial begin
        int total;
        wait (!rst);
        while (!started[TILES-1]) @(negedge clk);
        total = 0;
        for (int t = 0; t < TILES; t++) total += M[t];
        begin
            int limit;
            limit = cyc + 20000;
            while (got < total && cyc < limit) @(negedge clk);
            if (got < total) $display("TIMEOUT: %0d of %0d outputs", got, total);
        end
        repeat (5) @(negedge clk);
        $display("%s %0dx%0d %s: %0d tiles, %0d vectors, %0d MACs, %0d errors, %0d cycles in->last out, MAC utilisation %.1f%%",
                 NAME, R, C, stress ? "STRESS" : "FULL-RATE", TILES, got, macs, errors,
                 last_out - first_in + 1, 100.0 * macs / (R * C * (last_out - first_in + 1)));
        if (errors == 0 && got == total && exp_q.size() == 0) $display("PASS");
        else $display("FAIL");
        $finish;
    end
`ifdef PROBE
    `include "probe.svh"
`endif
endmodule
