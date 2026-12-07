// Output-stationary INT8 PE tile for abutted systolic arrays (ASAP7 hard tile).
// Every output comes straight from a flop; inputs come straight from a neighbour.
//   West -> east : a (8 b) with valid and last flags.   North -> south : b (8 b).
//   North -> south: result stream q (32 b) with qv.
// Each PE accumulates C[r][c] in place. When 'last' reaches it, the finished sum is
// captured into o and the accumulator restarts, so the next tile computes at once.
// Drain without broadcast: a PE forwards results arriving from above first, then sends
// its own. Column c's bottom PE emits rows 0..R-1 on consecutive cycles, R+c cycles
// after its own capture... (see README). Tiles must be K >= R+1 long.
`timescale 1ns/1ps
module pe_os #(
    parameter AW = 32
) (
    input  wire          clk,
    input  wire [7:0]    a_in,
    input  wire          av_in,          // a valid
    input  wire          al_in,          // last k of this tile
    output reg  [7:0]    a_out,
    output reg           av_out,
    output reg           al_out,
    input  wire [7:0]    b_in,
    output reg  [7:0]    b_out,
    input  wire [AW-1:0] q_in,           // results from the rows above
    input  wire          qv_in,
    output reg  [AW-1:0] q_out,
    output reg           qv_out
);
    reg  signed [AW-1:0] acc, o;
    reg                  pend;           // o holds a result not yet sent
    wire signed [AW-1:0] sum = acc + $signed(a_in) * $signed(b_in);
    wire                 cap = av_in & al_in;
    always @(posedge clk) begin
        a_out <= a_in; av_out <= av_in; al_out <= al_in;
        b_out <= b_in;
        if (av_in) acc <= al_in ? {AW{1'b0}} : sum;
        if (cap)   o   <= sum;
        if (qv_in)     q_out <= q_in;
        else if (pend) q_out <= o;
        qv_out <= qv_in | pend;
        pend   <= cap | (pend & qv_in);
    end
endmodule
