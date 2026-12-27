from flask import Flask, request, jsonify, render_template
import model

app = Flask(__name__)

def heat(i, grade, C, Si, Mn, P, S, Cr, ceq):
    el = {k: [round(a*.85, 4), a, round(a*1.15, 4)] for k, a in dict(C=C, Si=Si, Mn=Mn, P=P, S=S, Cr=Cr).items()}
    return {"id": i, "grade": grade, "ladle_weight": 90000, "el": el, "f": {"CEQ": ceq, "Mn/S": [20, 80]}}

DEFAULT = {
    "tundish": {"op_weight": 28000, "min_weight": 12000, "fill_rate": 80, "dt": 5, "density": 7000,
                "mix_start": 10, "heat_sep": 50, "mix_end": 90, "drain_below": 2, "transition_multiplier": 1},
    "k": [.1, .2, .4, .2, .1],
    "strands": [{"box": b, "width": 150, "thickness": 150, "speed": 2.4, "length": 14} for b in range(1, 6)],
    "formulas": [{"name": "CEQ", "num": "C+Mn/6+Cr/5", "den": 1}, {"name": "Mn/S", "num": "Mn", "den": "S"}],
    "heats": [heat("H1001", "S235", .12, .20, .60, .020, .018, .05, [.19, .26]),
              heat("H1002", "S355", .18, .35, 1.35, .018, .015, .12, [.38, .47]),
              heat("H1003", "C45", .45, .25, .70, .018, .020, .20, [.54, .68])]}

@app.get("/")
def index():
    return render_template("index.html", cfg=DEFAULT)

@app.post("/api/simulate")
def run():
    try:
        return jsonify(model.simulate(request.get_json()))
    except (ValueError, KeyError, TypeError, SyntaxError) as e:
        return jsonify(error=f"Check the input: {e}"), 400

if __name__ == "__main__":
    app.run(port=5000)
