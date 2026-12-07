// R x C array of abutted pe_os tiles: pure wiring, no logic between tiles.
// West: skewed A beats with valid/last. North: skewed B, result-stream inputs (idle).
// South: per-column result streams (rows 0..R-1 of each finished tile, in order).
`timescale 1ns/1ps
module sa8_os #(parameter R = 8, C = 8, AW = 32) (
    input  wire            clk,
    input  wire [R*8-1:0]  a_w,
    input  wire [R-1:0]    av_w,
    input  wire [R-1:0]    al_w,
    input  wire [C*8-1:0]  b_n,
    input  wire [C*AW-1:0] q_n,
    input  wire [C-1:0]    qv_n,
    output wire [C*AW-1:0] q_s,
    output wire [C-1:0]    qv_s
);
    wire [R*(C+1)*8-1:0]  ah;  wire [R*(C+1)-1:0] vh, lh;
    wire [(R+1)*C*8-1:0]  bv;
    wire [(R+1)*C*AW-1:0] qv;  wire [(R+1)*C-1:0] qvv;
    genvar r, c;
    generate
        for (r = 0; r < R; r = r + 1) begin : g_w
            assign ah[(r*(C+1))*8 +: 8] = a_w[r*8 +: 8];
            assign vh[r*(C+1)] = av_w[r];
            assign lh[r*(C+1)] = al_w[r];
        end
        for (c = 0; c < C; c = c + 1) begin : g_n
            assign bv[c*8 +: 8]    = b_n[c*8 +: 8];
            assign qv[c*AW +: AW]  = q_n[c*AW +: AW];
            assign qvv[c]          = qv_n[c];
            assign q_s[c*AW +: AW] = qv[(R*C+c)*AW +: AW];
            assign qv_s[c]         = qvv[R*C+c];
        end
        for (r = 0; r < R; r = r + 1) begin : row
            for (c = 0; c < C; c = c + 1) begin : col
                pe_os pe (
                    .clk(clk),
                    .a_in (ah[(r*(C+1)+c)*8 +: 8]),   .av_in (vh[r*(C+1)+c]),   .al_in (lh[r*(C+1)+c]),
                    .a_out(ah[(r*(C+1)+c+1)*8 +: 8]), .av_out(vh[r*(C+1)+c+1]), .al_out(lh[r*(C+1)+c+1]),
                    .b_in (bv[(r*C+c)*8 +: 8]),       .b_out (bv[((r+1)*C+c)*8 +: 8]),
                    .q_in (qv[(r*C+c)*AW +: AW]),     .qv_in (qvv[r*C+c]),
                    .q_out(qv[((r+1)*C+c)*AW +: AW]), .qv_out(qvv[(r+1)*C+c]));
            end
        end
    endgenerate
endmodule
