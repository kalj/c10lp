#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The joint proof (flow/jointproof.py, #96) on a small machine whose state is a number in the source and one register per state in the netlist, so that no
register of one side equals one of the other.  The search must find a proof, and the check must refuse: a changed netlist (each of 9), a changed set of
relations (each of 5), circuits outside the one-clock model (each of 6) and a design with a signal named like one of the comparison's own."""
import copy
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path[:0] = ["flow", "lib"]
import jointproof as J  # noqa: E402

GOLD = """module gold(input K, input A, input B, output Q, output [1:0] P);
  reg [1:0] s = 0; reg [1:0] n = 0;
  always @(posedge K) begin
    case (s) 0: if (A) s <= 1; 1: s <= B ? 2 : 0; 2: if (!A) s <= 3; 3: s <= 0; endcase
    if (s == 2) n <= n + 1;
  end
  assign Q = s == 3; assign P = s == 1 ? 2'bxx : n;
endmodule
"""
# z0 is 1 while the machine is NOT in state 0, so that every register starts at 0
GATE = """module gate(input K, input A, input B, output Q, output [1:0] P);
  reg z0 = 0, s1 = 0, s2 = 0, s3 = 0; reg [1:0] n = 0;
  always @(posedge K) begin
    z0 <= !((!z0 & !A) | (s1 & !B) | s3); s1 <= !z0 & A; s2 <= (s1 & B) | (s2 & A); s3 <= s2 & !A;
    n <= {n[1] ^ (s2 & n[0]), n[0] ^ s2};
  end
  assign Q = s3; assign P = s1 ? {A, 1'b0} : n;
endmodule
"""
ok = True


def check(what, good, more=""):
    global ok
    ok &= bool(good)
    print("ok:  " if good else "FAIL:", what, more)


def load(td, gold=GOLD, gate=GATE):
    f = os.path.join(td, "t.v")
    open(f, "w").write(gold + gate)
    return f"read_verilog {f}; proc; flatten; opt_clean"


def swap(text, a, b):
    assert text.count(a) == 1, a
    return text.replace(a, b)


with tempfile.TemporaryDirectory() as td:
    good = J.prove(load(td))
    check("two encodings of one machine are proven equal", good[0], good[1])

    for what, a, b in (("a state's condition", "s3 <= s2 & !A", "s3 <= s2 & A"), ("the way back", "| s3);", ");"), ("a counter bit", "n[0] ^ s2}", "n[0] | s2}"),
                       ("an output", "assign Q = s3", "assign Q = s2"), ("a start value", "s2 = 0", "s2 = 1"), ("the input read", "s1 <= !z0 & A", "s1 <= !z0 & B"),
                       ("an output that is stuck", "assign Q = s3", "assign Q = 0"), ("where the source's x ends", "assign P = s1 ?", "assign P = s2 ?"),
                       ("the carry", "(s2 & n[0])", "(s1 & n[0])")):
        r = J.prove(load(td, gate=swap(GATE, a, b)))
        check(f"a changed netlist isn't proven: {what}", not r[0], r[1][-60:])

    for what, a, b, say in (("falling edge", "always @(posedge K)", "always @(negedge K)", "falling edge"), ("an undriven signal", "assign Q = s3", "wire u; assign Q = s3 ^ u", "nothing drives"),
                            ("the clock read as data", "assign Q = s3", "assign Q = s3 & K", "clock as data"), ("an output missing", ", output [1:0] P", ", output [0:0] P", "different outputs"),
                            ("an asynchronous reset in use", "assign Q = s3", "reg r = 0; always @(posedge K or posedge A) if (A) r <= 0; else r <= B; assign Q = s3 ^ r", "asynchronous"),
                            ("a latch", "assign Q = s3", "reg l; always @* if (A) l = B; assign Q = s3 ^ l", "clock")):
        r = J.prove(load(td, gate=swap(GATE, a, b)))
        check(f"outside the model: {what}", not r[0] and say in r[1], r[1][-90:])

    check("the answer says that the source reads undefined values", "undefined values" in good[1])
    # a port named like one the comparison adds (#96): any_value (Kepler's pair), diff_Q (an input next to the output Q)
    X = """module gold(input K, input A, input B, output Q, output any_value); reg s = 0; always @(posedge K) s <= A ? 1'bx : B; assign Q = s; assign any_value = s; endmodule
module gate(input K, input A, input B, output Q, output any_value); reg s = 0; always @(posedge K) s <= A ? ~s : B; assign Q = s; assign any_value = ~s; endmodule
"""
    D = """module gold(input K, input diff_Q, input B, output Q); reg s = 0; always @(posedge K) s <= B; assign Q = s ^ diff_Q; endmodule
module gate(input K, input diff_Q, input B, output Q); reg s = 0; always @(posedge K) s <= B; assign Q = s; endmodule
"""
    for what, text, say in (("an output any_value", X, "found no relations"), ("the same circuits, output v", X.replace("any_value", "v"), "found no relations"),
                            ("an input diff_Q", D, "not proved"), ("the same circuits, input v", D.replace("diff_Q", "v"), "not proved"),
                            ("any_value inside one side", D.replace("diff_Q", "v").replace("assign Q = s ^ v", "wire any_value = s ^ v; assign Q = any_value"), "not proved"),
                            ("the name itself, escaped", D.replace("diff_Q", "\\\\$joint$diff$Q "), "")):
        r = J.prove(load(td, gold=text, gate=""))
        check(f"names of the comparison's own: {what}", not r[0] and say in r[1], r[1][-60:])
    # Kepler's control: turn round each output bit of the netlist and tie off each input it reads, one at a time; none may be proven
    for what, a, b in (("output Q inverted", "assign Q = s3", "assign Q = !s3"), ("output P[0] inverted", "{A, 1'b0} : n", "{A, 1'b0} : n ^ 2'd1"),
                       ("output P[1] inverted", "{A, 1'b0} : n", "{A, 1'b0} : n ^ 2'd2"), ("input A tied off", "s1 <= !z0 & A", "s1 <= !z0 & 1'b1"),
                       ("input B tied off", "s1 & !B", "s1 & 1'b1")):
        r = J.prove(load(td, gate=swap(GATE, a, b)))
        check(f"the whole chain sees: {what}", not r[0], r[1][-50:])
    d = {"gold": {"K": ("input", 1), "A": ("input", 1), "B": ("input", 1), "Q": ("output", 1), "P": ("output", 2)}}
    check("the design's ports are all there", J.prove(load(td), design=d)[0])
    for what, more in (("a port that is gone", {"R": ("output", 1)}), ("another width", {"P": ("output", 3)}), ("another direction", {"B": ("output", 1)})):
        r = J.prove(load(td), design={"gold": {**d["gold"], **more}})
        check(f"refused: {what}", not r[0] and "lost the design's port" in r[1], r[1])
    open(os.path.join(td, "none.aag"), "w").write("aag 1 1 0 0 0\n2\n")
    check("the check refuses a circuit without outputs", not J.check(os.path.join(td, "none.aag"), {"never": [], "equal": [], "mux": []})[0])

    import subprocess
    f = J.miter(load(td), td)
    subprocess.run([sys.executable, "flow/jointsearch.py", td], check=True, capture_output=True)
    rel = json.load(open(os.path.join(td, "rel.json")))
    check("the relations by themselves pass the check", J.check(f, rel)[0], str({k: len(v) for k, v in rel.items() if k[0] != "_"}))

    def other(change):
        r = copy.deepcopy(rel)
        change(r)
        return J.check(f, r)
    for what, change in (("no relations at all", lambda r: r.update(never=[], equal=[], mux=[])), ("a false 'never 1'", lambda r: r["never"].append([[0, 0]])),
                         ("a false 'equal'", lambda r: r["equal"].append([0, 1])), ("a relation that is false at the start", lambda r: r["never"].append([[0, 1]])),
                         ("a kind the check doesn't know", lambda r: r.update(always=[]))):
        r = other(change)
        check(f"the check refuses: {what}", not r[0], r[1][-50:])
# through the flow's entry, on a source and a netlist of its own: asked only when the usual proof has no answer, and only with the switch on
import snetlist as S  # noqa: E402

# the simulation by another program (Kepler, #96): a netlist that equals the source, one with a fault, and too little to compare
with tempfile.TemporaryDirectory() as td:
    src, net = f"{td}/s.v", f"{td}/n.json"
    for what, body, want in (("equal", "always @(posedge K) begin n <= n + {3'd0, A}; end assign Q = n[3] ^ B;", True),
                             ("a counter that counts B", "always @(posedge K) begin n <= n + {3'd0, B}; end assign Q = n[3] ^ B;", False)):
        text = "module t(input K, input A, input B, output Q); reg [3:0] n = 0; %s endmodule\n"
        open(src, "w").write(text % "always @(posedge K) begin n <= n + {3'd0, A}; end assign Q = n[3] ^ B;")
        open(f"{td}/g.v", "w").write(text % body)
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {td}/g.v; synth -flatten -top t; write_json {net}"], check=True)
        r = S.simulate_source(src, "t", net, cycles=3000)
        check(f"simulation side by side, {what}: {r[1]}", r[0] is want)
    r = S.prove_source_joint(src, "t", net)
    check(f"the joint proof isn't even asked then: {r[1]}", r[0] is False and r[1].kind == "different")
    open(src, "w").write("module t(input K, input A, input B, output Q); assign Q = 1'bx; endmodule\n")
    r = S.simulate_source(src, "t", net, cycles=100)
    check(f"a source that is never defined: {r[1]}", r[0] is None)

asked = []
S.prove_source_joint = lambda src, top: asked.append(src) or (True, "joint", None)
for on, first, want in (("1", (None, S.Reason("failed", "x"), None), "joint"), ("0", (None, S.Reason("failed", "x"), None), "x"), ("1", (False, S.Reason("different", "d"), None), "d"),
                        ("1", (True, "proven", None), "proven")):
    os.environ["C10LP_JOINT"] = on
    r = S.prove_source_patiently("s.v", "t", prove=lambda *a, **k: first)
    check(f"C10LP_JOINT={on}, the usual proof says {first[0]}: {r[1]}", r[1] == want)
check("asked once in these four", len(asked) == 1)
S._registers, usual = lambda top: 448, []               # a large design: the joint proof first; without an answer the usual one, and the joint one not again
for answer, want in ((True, "joint"), (None, "usual")):
    asked.clear()
    S.prove_source_joint = lambda src, top: asked.append(src) or (answer, "joint", None)  # noqa: B023
    for on in "10":
        os.environ["C10LP_JOINT"] = on
        r = S.prove_source_patiently("s.v", "t", prove=lambda *a, **k: usual.append(1) or (None, S.Reason("failed", "usual"), None))
        check(f"a large design, C10LP_JOINT={on}, the joint proof says {answer}: {r[1]}", r[1] == (want if on == "1" else "usual") and len(asked) == 1)
check("the usual proof was asked three times", len(usual) == 3)
print("PASS" if ok else "FAIL")
sys.exit(not ok)
