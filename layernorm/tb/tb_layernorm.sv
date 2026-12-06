// Self-checking testbench: streams golden rows through the LayerNorm unit with
// random input gaps and random output back-pressure, compares every beat.
`timescale 1ns/1ps
module tb_layernorm;
    localparam D = 192, LANES = 4, B_W = 24, NB = D / LANES, MAXROWS = 1024;
    logic clk = 0, rst = 1;
    always #0.5 clk = ~clk;                 // 1 GHz

    logic                 cfg_we = 0;
    logic [5:0]           cfg_addr;
    logic [LANES*8-1:0]   cfg_g;
    logic [LANES*B_W-1:0] cfg_b;
    logic [14:0]          cfg_m;
    logic [5:0]           cfg_sh;
    logic                 in_valid = 0, in_ready, out_valid, out_ready = 0, out_last;
    logic [LANES*8-1:0]   in_data = 0, out_data;

`ifdef GLS
    layernorm dut (.*);                     // post-layout netlist: parameters are baked in
`else
    layernorm #(.D(D), .LANES(LANES), .B_W(B_W)) dut (.*);
`endif

    logic [LANES*8-1:0]   in_mem  [0:MAXROWS*NB-1];
    logic [LANES*8-1:0]   exp_mem [0:MAXROWS*NB-1];
    logic [LANES*8-1:0]   g_mem   [0:NB-1];
    logic [LANES*B_W-1:0] b_mem   [0:NB-1];
    logic [31:0]          cfg     [0:2];
    string dir;
    int rows, nbeats, got = 0, errors = 0, stress, cycles = 0, first_out = -1;

    always @(posedge clk) cycles <= cycles + 1;

    initial begin
        if (!$value$plusargs("dir=%s", dir)) dir = "vectors";
        stress = $test$plusargs("stress");
        $readmemh({dir, "/in.hex"}, in_mem);
        $readmemh({dir, "/exp.hex"}, exp_mem);
        $readmemh({dir, "/g.hex"}, g_mem);
        $readmemh({dir, "/b.hex"}, b_mem);
        $readmemh({dir, "/cfg.hex"}, cfg);
        rows = cfg[0]; nbeats = rows * NB;
        cfg_m = cfg[1][14:0]; cfg_sh = cfg[2][5:0];
        repeat (4) @(posedge clk);
        rst = 0;
        for (int a = 0; a < NB; a++) begin
            @(negedge clk); cfg_we = 1; cfg_addr = a; cfg_g = g_mem[a]; cfg_b = b_mem[a];
        end
        @(negedge clk) cfg_we = 0;
        go = 1;
    end

    // driver: starts only after configuration is written
    logic go = 0;
    int idx = 0;                              // next beat to present
    always @(posedge clk) if (go) begin
        if (in_valid && in_ready) idx = idx + 1;              // beat accepted at this edge
        if (!in_valid || in_ready) begin
            if (idx < nbeats && (!stress || $urandom_range(0, 3) != 0)) begin
                in_valid <= 1;
                in_data  <= in_mem[idx];
            end else in_valid <= 0;
        end
        out_ready <= stress ? ($urandom_range(0, 3) != 0) : 1;
    end

    // optional activity dump for power analysis: +vcd=<file>, window of +vcd_cycles cycles
    // starting at the first output beat (steady state)
    string vcdf;
    int vcd_cycles = 2000, vcd_on = 0;
    always @(posedge clk) if (!rst && out_valid && vcdf != "" && vcd_on == 0) begin
        vcd_on = cycles;
        $dumpfile(vcdf);
        $dumpvars(0, dut);
    end
    always @(posedge clk) if (vcd_on > 0 && cycles == vcd_on + vcd_cycles) $dumpoff;
    initial begin
        if (!$value$plusargs("vcd=%s", vcdf)) vcdf = "";
        void'($value$plusargs("vcd_cycles=%d", vcd_cycles));
    end

    // checker
    always @(posedge clk) if (!rst && out_valid && out_ready) begin
        if (first_out < 0) first_out = cycles;
        if (out_data !== exp_mem[got]) begin
            errors++;
            if (errors <= 10) $display("MISMATCH beat %0d (row %0d): got %h exp %h", got, got / NB, out_data, exp_mem[got]);
        end
        if (out_last !== ((got % NB) == NB - 1)) begin
            errors++;
            $display("out_last wrong at beat %0d", got);
        end
        got++;
        if (got == nbeats) begin
            $display("%s: %0d rows, %0d beats, %0d errors, %0d cycles from first output, %.1f cycles/row",
                     stress ? "STRESS" : "FULL-RATE", rows, got, errors, cycles - first_out,
                     real'(cycles - first_out) / (rows - 1));
            if (errors == 0) $display("PASS"); else $display("FAIL");
            $finish;
        end
    end

    initial begin
        #2000000;
        $display("TIMEOUT: %0d of %0d beats", got, nbeats);
        $display("FAIL");
        $finish;
    end
endmodule
