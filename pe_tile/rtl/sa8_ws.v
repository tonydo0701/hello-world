// R x C array of abutted pe_ws tiles: pure wiring, no logic between tiles.
// Edge ports: activations (already skewed) on the west, weight-load chain and
// partial-sum inputs on the north, partial sums out on the south.
`timescale 1ns/1ps
module sa8_ws #(parameter R = 8, C = 8, PW = 19) (
    input  wire            clk,
    input  wire [R*8-1:0]  a_w,
    input  wire [R-1:0]    ab_w,
    input  wire [C*8-1:0]  w_n,
    input  wire [C-1:0]    ld_n,
    input  wire [C-1:0]    lb_n,
    input  wire [C*PW-1:0] p_n,
    output wire [C*PW-1:0] p_s
);
    wire [R*(C+1)*8-1:0]  ah;  wire [R*(C+1)-1:0] bh;
    wire [(R+1)*C*8-1:0]  wv;  wire [(R+1)*C-1:0] lv, bv;
    wire [(R+1)*C*PW-1:0] pv;
    genvar r, c;
    generate
        for (r = 0; r < R; r = r + 1) begin : g_w
            assign ah[(r*(C+1))*8 +: 8] = a_w[r*8 +: 8];
            assign bh[r*(C+1)]          = ab_w[r];
        end
        for (c = 0; c < C; c = c + 1) begin : g_n
            assign wv[c*8 +: 8]   = w_n[c*8 +: 8];
            assign lv[c]          = ld_n[c];
            assign bv[c]          = lb_n[c];
            assign pv[c*PW +: PW] = p_n[c*PW +: PW];
            assign p_s[c*PW +: PW] = pv[(R*C+c)*PW +: PW];
        end
        for (r = 0; r < R; r = r + 1) begin : row
            for (c = 0; c < C; c = c + 1) begin : col
                pe_ws pe (
                    .clk(clk),
                    .a_in (ah[(r*(C+1)+c)*8 +: 8]),   .ab_in (bh[r*(C+1)+c]),
                    .a_out(ah[(r*(C+1)+c+1)*8 +: 8]), .ab_out(bh[r*(C+1)+c+1]),
                    .w_in (wv[(r*C+c)*8 +: 8]),       .ld_in (lv[r*C+c]),       .lb_in (bv[r*C+c]),
                    .w_out(wv[((r+1)*C+c)*8 +: 8]),   .ld_out(lv[(r+1)*C+c]),   .lb_out(bv[(r+1)*C+c]),
                    .p_in (pv[(r*C+c)*PW +: PW]),     .p_out (pv[((r+1)*C+c)*PW +: PW]));
            end
        end
    endgenerate
endmodule
