module simpleadder(clk, A, B, S);
localparam BITWIDTH = 32;
input clk;
input [BITWIDTH - 1:0] A, B;
output reg [BITWIDTH - 1:0] S;



always @(posedge clk) begin
    S <= A + B;
end

endmodule