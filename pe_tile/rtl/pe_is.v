// Input-stationary INT8 PE tile (same hardware as pe_is, operand roles swapped) for abutted systolic arrays (ASAP7 hard tile).
// Every output comes straight from a flop; inputs come straight from a neighbour's
// outputs (west tile for a, north tile for w/ld/lb and p). No reset, no broadcast nets.
//
// Weight load ("first one wins"): the controller sends one burst per bank, top row's
// weight first: W[0], W[1], ..., W[R-1] on w with ld=1 and lb=bank, at least one idle
// cycle between bursts. Each PE keeps the first word of the burst that reaches it and
// passes the rest down with that slot emptied (ld=0), so row r keeps W[r].
// Row r is loaded 2r+1 cycles after the burst starts; tiles may stream on the other bank.
`timescale 1ns/1ps
module pe_is #(
    parameter PW = 19                    // partial sum: 16 + log2(8 rows)
) (
    input  wire          clk,
    input  wire [7:0]    b_in,           // moving weight, from the west
    input  wire          bb_in,          // bank this weight uses
    output reg  [7:0]    b_out,
    output reg           bb_out,
    input  wire [7:0]    x_in,           // input (activation) load chain, from the north
    input  wire          ld_in,
    input  wire          lb_in,
    output reg  [7:0]    x_out,
    output reg           ld_out,
    output reg           lb_out,
    input  wire [PW-1:0] p_in,           // partial sum, from the north
    output reg  [PW-1:0] p_out
);
    reg  [7:0] s0, s1;                   // stationary input, two banks
    reg        got;                      // this burst already gave us our word
    wire       take = ld_in & ~got;
    wire [7:0] sel  = bb_in ? s1 : s0;
    always @(posedge clk) begin
        if (take & ~lb_in) s0 <= x_in;
        if (take &  lb_in) s1 <= x_in;
        got    <= ld_in;
        x_out  <= x_in;
        ld_out <= ld_in & ~take;         // our slot leaves empty
        lb_out <= lb_in;
        b_out  <= b_in;
        bb_out <= bb_in;
        p_out  <= $signed(p_in) + $signed(b_in) * $signed(sel);
    end
endmodule
