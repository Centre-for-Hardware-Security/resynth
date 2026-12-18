module aes(clk, rst_n, go, plaintext, key, ciphertext, ready);
localparam WIDTH = 128;
input clk;
input rst_n;
input go;
input [WIDTH-1:0] plaintext;
input [WIDTH-1:0] key;
output reg [WIDTH-1:0] ciphertext; // combinational output
output reg ready; // combinational output

reg [WIDTH-1:0] aes_state, next_aes_state;
reg [127:0] current_key;
wire [127:0] next_key;
reg [3:0] state, next_state;

localparam [3:0] ST_R0 = 4'd0;
localparam [3:0] ST_R1 = 4'd1;
localparam [3:0] ST_R2 = 4'd2;
localparam [3:0] ST_R3 = 4'd3;
localparam [3:0] ST_R4 = 4'd4;
localparam [3:0] ST_R5 = 4'd5;
localparam [3:0] ST_R6 = 4'd6;
localparam [3:0] ST_R7 = 4'd7;
localparam [3:0] ST_R8 = 4'd8;
localparam [3:0] ST_R9 = 4'd9;
localparam [3:0] ST_R10 = 4'd10;
localparam [3:0] ST_END = 4'd11;
localparam [3:0] ST_PRELOAD = 4'd12;

reg [3:0] sch_round_number;

schedule scheduler (sch_round_number, current_key, next_key);

reg islast;
reg load_from_port;
// this is the round interface
//module round (state 128, roundkey 128, islast 1, next_state 128);
wire [127:0] from_round;
round #(.WIDTH(WIDTH)) rounder(aes_state, current_key, islast, from_round);

always @(posedge clk or negedge rst_n) begin
	if (rst_n == 1'b0) begin
		aes_state <= 128'd0;
		state <= ST_PRELOAD;
		current_key <= 128'd0;
	end
	else begin
		aes_state <= (load_from_port) ? plaintext : next_aes_state;
		state <= next_state;
		current_key <= (load_from_port) ? key : next_key;
		// on first real round, you have 
	end
end

always @(*) begin
	next_aes_state = aes_state;
	next_state = state;
	sch_round_number = 4'd0;
	islast = 1'b0;
	ciphertext = 128'd0;
	ready = 1'b0;
	load_from_port = 1'b0;

	case (state) 
		ST_PRELOAD: begin
			if (go) begin
				load_from_port = 1'b1;
				next_state = ST_R0;
			end
		end
		ST_R0: begin 
			next_aes_state = current_key ^ aes_state;
			next_state = ST_R1;
			sch_round_number = ST_R0;	
		end
		ST_R1: begin
			next_aes_state = from_round;
			next_state = ST_R2;
			sch_round_number = ST_R1;			
		end
		ST_R2: begin
			next_aes_state = from_round;
			next_state = ST_R3;
			sch_round_number = ST_R2;			
		end
		ST_R3: begin
			next_aes_state = from_round;
			next_state = ST_R4;
			sch_round_number = ST_R3;			
		end
		ST_R4: begin
			next_aes_state = from_round;
			next_state = ST_R5;
			sch_round_number = ST_R4;			
		end
		ST_R5: begin
			next_aes_state = from_round;
			next_state = ST_R6;
			sch_round_number = ST_R5;			
		end
		ST_R6: begin
			next_aes_state = from_round;
			next_state = ST_R7;
			sch_round_number = ST_R6;			
		end
		ST_R7: begin
			next_aes_state = from_round;
			next_state = ST_R8;
			sch_round_number = ST_R7;			
		end
		ST_R8: begin
			next_aes_state = from_round;
			next_state = ST_R9;
			sch_round_number = ST_R8;			
		end
		ST_R9: begin
			next_aes_state = from_round;
			next_state = ST_R10;
			sch_round_number = ST_R9;			
		end
		ST_R10: begin
			next_aes_state = from_round;
			next_state = ST_END;
			sch_round_number = ST_R10;
			islast = 1'b1;
		end
		ST_END: begin
			next_state = ST_END;	
			ready = 1;
			ciphertext = aes_state;
		end
	endcase
end

endmodule

