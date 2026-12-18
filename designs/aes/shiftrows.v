module shiftrows(before, after);
parameter WIDTH = 128;

input [WIDTH-1:0] before;
output [WIDTH-1:0] after;

assign after[127:120] = before[127:120];  
assign after[119:112] = before[87:80];
assign after[111:104] = before[47:40];
assign after[103:96] = before[7:0];
   
assign after[95:88] = before[95:88];
assign after[87:80] = before[55:48];
assign after[79:72] = before[15:8];
assign after[71:64] = before[103:96];
   
assign after[63:56] = before[63:56];
assign after[55:48] = before[23:16];
assign after[47:40] = before[111:104];
assign after[39:32] = before[71:64];
   
assign after[31:24] = before[31:24];
assign after[23:16] = before[119:112];
assign after[15:8] = before[79:72];
assign after[7:0] = before[39:32]; 

endmodule
