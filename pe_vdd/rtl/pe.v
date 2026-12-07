// One weight-stationary systolic PE, signed BW x BW multiply, PW-bit partial sum.
// Same datapath as one cell of systolic3/rtl/sa_ws.v (single weight bank):
//   a_q, p_q model the neighbour PEs' output registers, so the timed path is the
//   real array path: a_q * w + p_q -> p_out register.
//   BW=8 -> PW=20 (16 + log2 16), BW=4 -> PW=12 (8 + log2 16).
`timescale 1ns/1ps
module pe #(
    parameter BW = 8,
    parameter PW = 2*BW + 4
) (
    input  wire          clk,
    input  wire          rst,
    input  wire          w_load,
    input  wire [BW-1:0] w_in,
    input  wire          v_in,
    input  wire [BW-1:0] a_in,
    input  wire [PW-1:0] p_in,
    output reg           v_out,
    output reg  [BW-1:0] a_out,
    output reg  [PW-1:0] p_out
);
    reg          v_q;
    reg [BW-1:0] a_q, w;
    reg [PW-1:0] p_q;
    always @(posedge clk) begin
        if (rst) begin v_q <= 1'b0; v_out <= 1'b0; end
        else     begin v_q <= v_in; v_out <= v_q; end
        a_q <= a_in;
        p_q <= p_in;
        if (w_load) w <= w_in;
        a_out <= a_q;
        p_out <= $signed(p_q) + $signed(a_q) * $signed(w);
    end
endmodule
