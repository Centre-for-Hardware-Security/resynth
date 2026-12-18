module subbytes(before, after);
parameter WIDTH = 128;

input [WIDTH-1:0] before;
output [WIDTH-1:0] after;

sbox q0(.before(before[127:120]),.after(after[127:120]) );
sbox q1(.before(before[119:112]),.after(after[119:112]) );
sbox q2(.before(before[111:104]),.after(after[111:104]) );
sbox q3(.before(before[103:96]),.after(after[103:96]) );
     
sbox q4(.before(before[95:88]),.after(after[95:88]) );
sbox q5(.before(before[87:80]),.after(after[87:80]) );
sbox q6(.before(before[79:72]),.after(after[79:72]) );
sbox q7(.before(before[71:64]),.after(after[71:64]) );
     
sbox q8(.before(before[63:56]),.after(after[63:56]) );
sbox q9(.before(before[55:48]),.after(after[55:48]) );
sbox q10(.before(before[47:40]),.after(after[47:40]) );
sbox q11(.before(before[39:32]),.after(after[39:32]) );
     
sbox q12(.before(before[31:24]),.after(after[31:24]) );
sbox q13(.before(before[23:16]),.after(after[23:16]) );
sbox q14(.before(before[15:8]),.after(after[15:8]) );
sbox q16(.before(before[7:0]),.after(after[7:0]) );

endmodule
