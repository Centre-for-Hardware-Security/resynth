module mixcolumns (before, after);
parameter WIDTH = 128;

input [WIDTH-1:0] before;
output [WIDTH-1:0] after;

    
function [7:0] galois1;
input [7:0] before;
galois1=before;
endfunction

function [7:0] galois2;
input [7:0] before;
begin
	if (before[7]==1'b0) galois2=before << 1;
	else galois2 = (before << 1) ^ 8'b00011011;
end
endfunction

function [7:0] galois3;
input [7:0] before;
begin
	galois3 = galois2(before) ^ before;
end
endfunction

wire [7:0] a00, a10, a20, a30;
wire [7:0] a01, a11, a21, a31;
wire [7:0] a02, a12, a22, a32;
wire [7:0] a03, a13, a23, a33;

assign a00 = before[127:120];
assign a10 = before[119:112];
assign a20 = before[111:104];
assign a30 = before[103:96];

assign a01 = before[95:88];
assign a11 = before[87:80];
assign a21 = before[79:72];
assign a31 = before[71:64];

assign a02 = before[63:56];
assign a12 = before[55:48];
assign a22 = before[47:40];
assign a32 = before[39:32];

assign a03 = before[31:24];
assign a13 = before[23:16];
assign a23 = before[15:8];
assign a33 = before[7:0];

//assign after[127:120] = galois2(a00) ^ galois1(a01) ^ galois1(a02) ^ galois3(a03);
//assign after[119:112] = galois2(a10) ^ galois1(a11) ^ galois1(a12) ^ galois3(a13);
//assign after[111:104] = galois2(a20) ^ galois1(a21) ^ galois1(a22) ^ galois3(a23);
//assign after[103:96]  = galois2(a30) ^ galois1(a31) ^ galois1(a32) ^ galois3(a33);

//assign after[95:88] = galois3(a00) ^ galois2(a01) ^ galois1(a02) ^ galois1(a03);
//assign after[87:80] = galois3(a10) ^ galois2(a11) ^ galois1(a12) ^ galois1(a13);
//assign after[79:72] = galois3(a20) ^ galois2(a21) ^ galois1(a22) ^ galois1(a23);
//assign after[71:64] = galois3(a30) ^ galois2(a31) ^ galois1(a32) ^ galois1(a33);

//assign after[63:56] = galois1(a00) ^ galois3(a01) ^ galois2(a02) ^ galois1(a03);
//assign after[55:48] = galois1(a10) ^ galois3(a11) ^ galois2(a12) ^ galois1(a13);
//assign after[47:40] = galois1(a20) ^ galois3(a21) ^ galois2(a22) ^ galois1(a23);
//assign after[39:32] = galois1(a30) ^ galois3(a31) ^ galois2(a32) ^ galois1(a33);

//assign after[31:24] = galois1(a00) ^ galois1(a01) ^ galois3(a02) ^ galois2(a03);
//assign after[23:16] = galois1(a10) ^ galois1(a11) ^ galois3(a12) ^ galois2(a13);
//assign after[15:8]  = galois1(a20) ^ galois1(a21) ^ galois3(a22) ^ galois2(a23);
//assign after[7:0]   = galois1(a30) ^ galois1(a31) ^ galois3(a32) ^ galois2(a33);

assign after[127:120] = galois2(a00) ^ galois3(a10) ^ galois1(a20) ^ galois1(a30);
assign after[119:112] = galois1(a00) ^ galois2(a10) ^ galois3(a20) ^ galois1(a30);
assign after[111:104] = galois1(a00) ^ galois1(a10) ^ galois2(a20) ^ galois3(a30);
assign after[103:96]  = galois3(a00) ^ galois1(a10) ^ galois1(a20) ^ galois2(a30);

assign after[95:88] = galois2(a01) ^ galois3(a11) ^ galois1(a21) ^ galois1(a31);
assign after[87:80] = galois1(a01) ^ galois2(a11) ^ galois3(a21) ^ galois1(a31);
assign after[79:72] = galois1(a01) ^ galois1(a11) ^ galois2(a21) ^ galois3(a31);
assign after[71:64] = galois3(a01) ^ galois1(a11) ^ galois1(a21) ^ galois2(a31);

assign after[63:56] = galois2(a02) ^ galois3(a12) ^ galois1(a22) ^ galois1(a32);
assign after[55:48] = galois1(a02) ^ galois2(a12) ^ galois3(a22) ^ galois1(a32);
assign after[47:40] = galois1(a02) ^ galois1(a12) ^ galois2(a22) ^ galois3(a32);
assign after[39:32] = galois3(a02) ^ galois1(a12) ^ galois1(a22) ^ galois2(a32);

assign after[31:24] = galois2(a03) ^ galois3(a13) ^ galois1(a23) ^ galois1(a33);
assign after[23:16] = galois1(a03) ^ galois2(a13) ^ galois3(a23) ^ galois1(a33);
assign after[15:8]  = galois1(a03) ^ galois1(a13) ^ galois2(a23) ^ galois3(a33);
assign after[7:0]   = galois3(a03) ^ galois1(a13) ^ galois1(a23) ^ galois2(a33);



endmodule

