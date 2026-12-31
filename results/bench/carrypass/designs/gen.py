# #96 carry-pass test (Tycho 31 Dec): an N-bit adder written as an explicit chain of C10LP_ALU cells (one LE in
# arithmetic mode each, yosys/c10lp_alu_sim.v: sum = M[8 + a + 2b + 4cin], carry-out = M[a + 2b + 4cin]), with a
# pass element (carry-out = carry-in for any a, b; sum unused) at the given chain indices. Usage:
#   gen.py NAME BITS PASS(comma list) comb|reg   -> NAME.v
import sys
name, bits, pas, kind = sys.argv[1], int(sys.argv[2]), [int(x) for x in sys.argv[3].split(",") if x], sys.argv[4]
def mask(start):
    m = 0
    for k in range(8):
        a, b, c = k & 1, (k >> 1) & 1, 0 if start else (k >> 2) & 1
        m |= ((a & b) | (c & (a ^ b))) << k
        m |= (a ^ b ^ c) << (8 + k)
    return m
PASS = 0xF0F0          # carry-out = cin (bits 0..7: 0 for cin = 0, 1 for cin = 1); sum = cin too (unused)
n = bits + len(pas)
L = [f"// {name}: a {bits}-bit adder as one chain of {n} C10LP_ALU cells; pass elements (carry-out = carry-in, mask 16'h{PASS:04X}, "
     f"no data inputs, sum unused) at chain index {', '.join(map(str, pas)) or 'none'}; sums {'registered in the chain LEs' if kind == 'reg' else 'unregistered into LUTs'}",
     f"module {name}(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);",
     f"  reg [{bits - 1}:0] x = 0, y = 0;",
     f"  always @(posedge K) begin x <= {{x[{bits - 2}:0], A ^ C}}; y <= {{y[{bits - 2}:0], B ^ D}}; end",
     f"  wire [{bits - 1}:0] s;", f"  wire [{n}:0] c;"]
j = 0
for i in range(n):
    start = i == 0
    if i in pas:
        L.append(f"  wire ps{i};                                   // the pass element's sum: read by nothing")
        L.append(f"  (* keep *) C10LP_ALU #(.MASK(16'h{PASS:04X}), .CHAIN_START(0)) e{i} (.A(1'b0), .B(1'b0), .CI(c[{i}]), .S(ps{i}), .CO(c[{i + 1}]));")
    else:
        L.append(f"  C10LP_ALU #(.MASK(16'h{mask(start):04X}), .CHAIN_START({int(start)})) e{i} (.A(x[{j}]), .B(y[{j}]), "
                 f".CI({'1' + chr(39) + 'b0' if start else f'c[{i}]'}), .S(s[{j}]), .CO(c[{i + 1}]));")
        j += 1
assert j == bits
if kind == "reg":
    L += [f"  reg [{bits - 1}:0] sr = 0;", "  always @(posedge K) sr <= s;"]; sv = "sr"
else:
    sv = "s"
L += [f"  reg [{bits // 2 - 1}:0] p = 0;", "  integer i;",
      f"  always @(posedge K) for (i = 0; i < {bits // 2}; i = i + 1) p[i] <= {sv}[2*i] ^ {sv}[2*i+1] ^ (i[0] ? A : B);",
      "  reg q = 0;", "  always @(posedge K) q <= ^p;", "  assign Q = q;", "endmodule", ""]
open(name + ".v", "w").write("\n".join(L))
