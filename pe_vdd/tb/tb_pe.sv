// Self-checking PE testbench: random weights (reloaded every 16 cycles), random
// activations and partial sums every cycle; p_out = p_in + a*w two cycles later.
// +vcd=<file> dumps activity for power, +cycles=N sets the run length.
`timescale 1ns/1ps
module tb;
    parameter int BW = 8, PW = 2*BW + 4;
    real T = 1.0;
    logic clk = 0, rst = 1;
    always #(T/2) clk = ~clk;
    logic w_load = 0, v_in = 0;
    logic [BW-1:0] w_in = 0, a_in = 0;
    logic [PW-1:0] p_in = 0;
    wire v_out; wire [BW-1:0] a_out; wire [PW-1:0] p_out;
`ifdef GLS
    pe dut (.*);
`else
    pe #(.BW(BW)) dut (.*);
`endif
    logic [PW-1:0] exp_q [$];
    int errors = 0, checked = 0, n = 2000;
    logic signed [BW-1:0] wcur = 0;
    initial begin
        string vcd;
        void'($value$plusargs("cycles=%d", n));
        if ($value$plusargs("vcd=%s", vcd)) begin $dumpfile(vcd); $dumpvars(0, dut); end
        repeat (3) @(negedge clk); rst = 0;
        for (int i = 0; i < n; i++) begin
            @(negedge clk);
            w_load = (i % 16 == 0);
            if (w_load) begin w_in = $urandom; wcur = w_in; end
            v_in = 1; a_in = $urandom; p_in = $urandom;
            if (i % 16 != 0) exp_q.push_back($signed(p_in) + $signed(a_in) * wcur);
            else exp_q.push_back('x);      // weight changes this cycle: skip check
        end
        @(negedge clk) v_in = 0;
        repeat (4) @(negedge clk);
        $display("INT%0d PE: %0d checked, %0d errors", BW, checked, errors);
        if (errors == 0 && checked > 0) $display("PASS"); else $display("FAIL");
        $finish;
    end
    always @(negedge clk) if (!rst && v_out) begin
        logic [PW-1:0] e;
        e = exp_q.pop_front();
        if (!$isunknown(e)) begin
            checked++;
            if (p_out !== e) begin errors++; if (errors < 5) $display("ERR got %h exp %h", p_out, e); end
        end
    end
endmodule
