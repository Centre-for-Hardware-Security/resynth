module nandtree_64(clk, A, S);
localparam TREESIZE = 64;
input clk;
input [TREESIZE:0] A;
output [TREESIZE-1:0] S;
// output reg [TREESIZE-1:0] Sreg;

genvar i;
generate
    for (i = 0; i < TREESIZE; i = i + 1) begin
        if (i == 0) begin
            nand(S[0], A[1], A[0]); 
        end
        else begin
            nand(S[i], A[i+1], S[i-1]);
        end
    end
endgenerate


// always @(posedge clk) begin
//     Sreg <= S;
// end

endmodule