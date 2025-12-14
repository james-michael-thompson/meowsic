"""
Flask web service for converting MIDI files to audio using Sfizz.
"""

import os
import subprocess
import tempfile
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_file

from renderers import RenderError
from renderers.sfizz import SfizzRenderer


app = Flask(__name__)

# Configuration from environment
INSTRUMENT_DIR = Path(os.environ.get("INSTRUMENT_DIR", "/instruments"))
DEFAULT_INSTRUMENT = os.environ.get("DEFAULT_INSTRUMENT", "piano")
SAMPLE_RATE = int(os.environ.get("SAMPLE_RATE", "44100"))

# Supported output formats and their MIME types
FORMATS = {
    "wav": {"mime": "audio/wav", "ext": "wav"},
    "mp3": {"mime": "audio/mpeg", "ext": "mp3"},
    "ogg": {"mime": "audio/ogg", "ext": "ogg"},
}

# Initialize renderer
renderer = SfizzRenderer()


def get_instrument_path(instrument_name: str) -> Path:
    """
    Get the path to an instrument's SFZ file.

    Expects structure: /instruments/<name>/<name>.sfz
    """
    instrument_dir = INSTRUMENT_DIR / instrument_name
    sfz_file = instrument_dir / f"{instrument_name}.sfz"
    return sfz_file


def list_instruments() -> list[dict]:
    """
    Scan the instrument directory for available instruments.

    Returns a list of dicts with instrument info.
    """
    instruments = []

    if not INSTRUMENT_DIR.exists():
        return instruments

    for entry in INSTRUMENT_DIR.iterdir():
        if not entry.is_dir():
            continue

        sfz_file = entry / f"{entry.name}.sfz"
        if sfz_file.exists():
            instruments.append({
                "name": entry.name,
                "path": str(sfz_file),
            })

    return sorted(instruments, key=lambda x: x["name"])


def convert_audio(input_path: Path, output_path: Path, output_format: str, gain: float = 1.0) -> None:
    """
    Convert audio file to the specified format using ffmpeg.

    Args:
        input_path: Path to input WAV file
        output_path: Path for output file
        output_format: Target format (mp3, ogg, wav)
        gain: Volume multiplier (applied via ffmpeg filter)
    """
    cmd = ["ffmpeg", "-y", "-i", str(input_path)]

    # Apply gain filter if not 1.0
    if gain != 1.0:
        cmd.extend(["-af", f"volume={gain}"])

    if output_format == "wav":
        cmd.extend(["-codec:a", "pcm_s16le"])
    elif output_format == "mp3":
        cmd.extend(["-codec:a", "libmp3lame", "-q:a", "2"])
    elif output_format == "ogg":
        cmd.extend(["-codec:a", "libvorbis", "-q:a", "4"])

    cmd.append(str(output_path))

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg conversion failed: {result.stderr}")


@app.route("/", methods=["GET"])
def index():
    """API documentation and interactive render form."""
    instrument_list = list_instruments()
    instrument_options = "\n".join(
        f'                <option value="{i["name"]}">{i["name"]}</option>'
        for i in instrument_list
    )

    return f"""<!DOCTYPE html>
<html>
<head>
    <title>Meowsic - MIDI to Audio</title>
    <style>
        body {{ font-family: system-ui, sans-serif; max-width: 800px; margin: 2rem auto; padding: 0 1rem; }}
        h1 {{ border-bottom: 2px solid #333; padding-bottom: 0.5rem; }}
        h2 {{ color: #555; margin-top: 2rem; }}
        code {{ background: #f4f4f4; padding: 0.2rem 0.4rem; border-radius: 3px; }}
        pre {{ background: #f4f4f4; padding: 1rem; border-radius: 5px; overflow-x: auto; }}
        .endpoint {{ margin: 1rem 0; padding: 1rem; border-left: 3px solid #007bff; background: #f8f9fa; }}
        .method {{ font-weight: bold; color: #007bff; }}
        form {{ background: #f8f9fa; padding: 1.5rem; border-radius: 5px; margin: 1rem 0; }}
        label {{ display: block; margin: 0.5rem 0 0.25rem; font-weight: bold; }}
        input, select {{ padding: 0.5rem; margin-bottom: 0.5rem; width: 100%; box-sizing: border-box; }}
        button {{ background: #007bff; color: white; padding: 0.75rem 1.5rem; border: none; border-radius: 5px; cursor: pointer; font-size: 1rem; }}
        button:hover {{ background: #0056b3; }}
        #status {{ margin-top: 1rem; padding: 1rem; border-radius: 5px; display: none; }}
        #status.error {{ background: #f8d7da; color: #721c24; display: block; }}
        #status.success {{ background: #d4edda; color: #155724; display: block; }}
    </style>
</head>
<body>
    <h1>Meowsic</h1>
    <p>MIDI to audio rendering service using SFZ instruments.</p>

    <h2>Try it out</h2>
    <form id="renderForm" enctype="multipart/form-data">
        <label for="file">MIDI File</label>
        <input type="file" id="file" name="file" accept=".mid,.midi" required>

        <label for="instrument">Instrument</label>
        <select id="instrument" name="instrument">
{instrument_options}
        </select>

        <label for="format">Output Format</label>
        <select id="format" name="format">
            <option value="mp3">MP3</option>
            <option value="wav">WAV</option>
            <option value="ogg">OGG</option>
        </select>

        <label for="gain">Gain (0.1 - 2.0)</label>
        <input type="number" id="gain" name="gain" value="1.0" min="0.1" max="2.0" step="0.1">

        <button type="submit">Render</button>
        <div id="status"></div>
    </form>

    <h2>API Endpoints</h2>

    <div class="endpoint">
        <span class="method">GET</span> <code>/health</code>
        <p>Health check endpoint.</p>
        <pre>curl {request.host_url}health</pre>
    </div>

    <div class="endpoint">
        <span class="method">GET</span> <code>/instruments</code>
        <p>List available instruments.</p>
        <pre>curl {request.host_url}instruments</pre>
    </div>

    <div class="endpoint">
        <span class="method">POST</span> <code>/render</code>
        <p>Render a MIDI file to audio.</p>
        <p><strong>Query parameters:</strong></p>
        <ul>
            <li><code>format</code> - Output format: wav, mp3, ogg (default: mp3)</li>
            <li><code>gain</code> - Volume gain 0.1-2.0 (default: 1.0)</li>
            <li><code>instrument</code> - Instrument name (default: {DEFAULT_INSTRUMENT})</li>
        </ul>
        <p><strong>Body:</strong> multipart/form-data with MIDI file as "file"</p>
        <pre>curl -X POST -F "file=@song.mid" "{request.host_url}render?format=mp3" -o output.mp3</pre>
    </div>

    <script>
        document.getElementById('renderForm').addEventListener('submit', async (e) => {{
            e.preventDefault();
            const status = document.getElementById('status');
            status.className = '';
            status.style.display = 'none';

            const formData = new FormData();
            formData.append('file', document.getElementById('file').files[0]);

            const params = new URLSearchParams({{
                format: document.getElementById('format').value,
                gain: document.getElementById('gain').value,
                instrument: document.getElementById('instrument').value,
            }});

            try {{
                status.textContent = 'Rendering...';
                status.className = 'success';
                status.style.display = 'block';

                const response = await fetch('/render?' + params, {{
                    method: 'POST',
                    body: formData,
                }});

                if (!response.ok) {{
                    const err = await response.json();
                    throw new Error(err.error || 'Render failed');
                }}

                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = 'rendered.' + document.getElementById('format').value;
                a.click();
                URL.revokeObjectURL(url);

                status.textContent = 'Download started!';
                status.className = 'success';
            }} catch (err) {{
                status.textContent = 'Error: ' + err.message;
                status.className = 'error';
            }}
        }});
    </script>
</body>
</html>
"""


@app.route("/health", methods=["GET"])
def health():
    """Simple health check endpoint."""
    return jsonify({"status": "healthy"})


@app.route("/instruments", methods=["GET"])
def instruments():
    """List available instruments."""
    instrument_list = list_instruments()
    return jsonify({
        "instruments": instrument_list,
        "default": DEFAULT_INSTRUMENT,
    })


@app.route("/render", methods=["POST"])
def render():
    """
    Render a MIDI file to audio.

    Query params:
        format: Output format (wav, mp3, ogg). Default: mp3
        gain: Output gain 0.1-2.0. Default: 1.0
        instrument: Instrument name. Default: from config

    Body:
        MIDI file upload (multipart/form-data with key 'file')

    Returns:
        Audio file in requested format
    """
    # Validate file upload
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    midi_file = request.files["file"]
    if midi_file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    # Parse query parameters
    output_format = request.args.get("format", "mp3").lower()
    if output_format not in FORMATS:
        return jsonify({
            "error": f"Invalid format. Supported: {', '.join(FORMATS.keys())}"
        }), 400

    try:
        gain = float(request.args.get("gain", "1.0"))
        if not 0.1 <= gain <= 2.0:
            raise ValueError()
    except ValueError:
        return jsonify({"error": "Gain must be a number between 0.1 and 2.0"}), 400

    instrument_name = request.args.get("instrument", DEFAULT_INSTRUMENT)
    instrument_path = get_instrument_path(instrument_name)

    if not instrument_path.exists():
        available = [i["name"] for i in list_instruments()]
        return jsonify({
            "error": f"Instrument '{instrument_name}' not found",
            "available": available,
        }), 404

    # Create temp directory for this render
    temp_dir = Path(tempfile.mkdtemp(prefix="meowsic_"))

    try:
        # Save uploaded MIDI file
        request_id = uuid.uuid4().hex[:8]
        midi_path = temp_dir / f"{request_id}.mid"
        midi_file.save(midi_path)

        # Render to WAV (use _raw suffix to avoid collision with final output)
        wav_path = temp_dir / f"{request_id}_raw.wav"
        try:
            renderer.render(
                midi_path=midi_path,
                output_path=wav_path,
                instrument_path=instrument_path,
                sample_rate=SAMPLE_RATE,
                gain=gain,
            )
        except RenderError as e:
            return jsonify({"error": str(e)}), 500

        # Convert to requested format
        format_info = FORMATS[output_format]
        output_path = temp_dir / f"{request_id}.{format_info['ext']}"

        try:
            convert_audio(wav_path, output_path, output_format, gain)
        except RuntimeError as e:
            return jsonify({"error": str(e)}), 500

        # Send the file
        return send_file(
            output_path,
            mimetype=format_info["mime"],
            as_attachment=True,
            download_name=f"rendered.{format_info['ext']}",
        )

    finally:
        # Cleanup temp files
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
