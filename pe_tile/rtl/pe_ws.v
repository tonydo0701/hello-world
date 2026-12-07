// Weight-stationary INT8 PE tile for abutted systolic arrays (ASAP7 hard tile).
// Every output comes straight from a flop; inputs come straight from a neighbour's
// outputs (west tile for a, north tile for w/ld/lb and p). No reset, no broadcast nets.
//
// Weight load ("first one wins"): the controller sends one burst per bank, top row's
// weight first: W[0], W[1], ..., W[R-1] on w with ld=1 and lb=bank, at least one idle
// cycle between bursts. Each PE keeps the first word of the burst that reaches it and
// passes the rest down with that slot emptied (ld=0), so row r keeps W[r].
// Row r is loaded 2r+1 cycles after the burst starts; tiles may stream on the other bank.
`timescale 1ns/1ps
module pe_ws #(
    parameter PW = 19                    // partial sum: 16 + log2(8 rows)
) (
    input  wire          clk,
    input  wire [7:0]    a_in,           // moving activation, from the west
    input  wire          ab_in,          // bank this activation uses
    output reg  [7:0]    a_out,
    output reg           ab_out,
    input  wire [7:0]    w_in,           // weight load chain, from the north
    input  wire          ld_in,
    input  wire          lb_in,
    output reg  [7:0]    w_out,
    output reg           ld_out,
    output reg           lb_out,
    input  wire [PW-1:0] p_in,           // partial sum, from the north
    output reg  [PW-1:0] p_out
);
    reg  [7:0] s0, s1;                   // stationary weight, two banks
    reg        got;                      // this burst already gave us our word
    wire       take = ld_in & ~got;
    wire [7:0] sel  = ab_in ? s1 : s0;
    always @(posedge clk) begin
        if (take & ~lb_in) s0 <= w_in;
        if (take &  lb_in) s1 <= w_in;
        got    <= ld_in;
        w_out  <= w_in;
        ld_out <= ld_in & ~take;         // our slot leaves empty
        lb_out <= lb_in;
        a_out  <= a_in;
        ab_out <= ab_in;
        p_out  <= $signed(p_in) + $signed(a_in) * $signed(sel);
    end
endmodule
