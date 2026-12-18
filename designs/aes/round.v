module round (state, roundkey, islast, next_state);
parameter WIDTH = 128;

input [WIDTH-1:0] state;
input [WIDTH-1:0] roundkey;
input islast;

output [WIDTH-1:0] next_state;

wire [WIDTH-1:0] after_subbytes;
wire [WIDTH-1:0] after_shiftrows;
wire [WIDTH-1:0] after_mixcolumns;

subbytes subbytes (state, after_subbytes);
shiftrows shiftrows (after_subbytes, after_shiftrows);
mixcolumns mixcolumns (after_shiftrows, after_mixcolumns);

assign next_state = (islast==1'b0) ? roundkey ^ after_mixcolumns : roundkey ^ after_shiftrows ;

endmodule
