from flask import Flask
import threading
import webbrowser
import time                                   
app = Flask(__name__)                                                                       @app.route("/")                               def home():                                       return """                                <!DOCTYPE html>
<html>                                        <head>
<meta name="viewport" content="width=device-width, initial-scale=1">

<style>

body {
    margin: 0;
    height: 100vh;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    transition: background 0.3s ease;
    font-family: Arial;
}

#infoBox {
    background: white;
    border: 3px solid black;
    border-radius: 12px;
    padding: 15px 25px;
    text-align: center;
    margin-bottom: 40px;
    min-width: 220px;
}

#rgbText, #colorText {
    font-size: 1.4em;
    font-weight: bold;
    color: black;
    margin: 5px 0;
}

button {
    width: 200px;
    height: 80px;
    font-size: 1.6em;
    font-weight: bold;
    border: none;
    border-radius: 15px;
    background: #222;
    color: white;
    cursor: pointer;
    box-shadow: 0 10px 25px rgba(0,0,0,0.3);
}

button:active {
    transform: scale(0.97);
}

</style>

<script>

function randomColor() {
    let r = Math.floor(Math.random() * 256);
    let g = Math.floor(Math.random() * 256);
    let b = Math.floor(Math.random() * 256);

    let hex = "#" +
        r.toString(16).padStart(2, "0") +
        g.toString(16).padStart(2, "0") +
        b.toString(16).padStart(2, "0");

    document.body.style.background = "rgb(" + r + "," + g + "," + b + ")";

    document.getElementById("rgbText").innerText =
        "rgb: (" + r + ", " + g + ", " + b + ")";

    document.getElementById("colorText").innerText =
        "Hex: " + hex;
}

</script>

</head>

<body>

<div id="infoBox">
    <div id="rgbText">rgb: (0, 0, 0)</div>
    <div id="colorText">Hex: #000000</div>
</div>

<button onclick="randomColor()">Color</button>

</body>
</html>
"""



if __name__ == "__main__":
    app.run(port=8700)

