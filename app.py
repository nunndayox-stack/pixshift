from flask import Flask, request, send_file, render_template
from PIL import Image, ImageEnhance
import io
import zipfile
import random
import os

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB

def process_image(file_bytes, filename, fmt='JPEG', quality=92, noise_level=1):
    img = Image.open(io.BytesIO(file_bytes)).convert('RGB')
    w, h = img.size

    # Step1: リサイズ→元に戻す（ハッシュ破壊）
    img = img.resize((w + 1, h + 1), Image.LANCZOS)
    img = img.resize((w, h), Image.LANCZOS)

    # Step2: ランダムノイズ
    import numpy as np
    arr = np.array(img, dtype=np.float32)
    noise_amt = noise_level * 2
    noise = np.random.uniform(-noise_amt, noise_amt, arr.shape)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)

    # Step3: 明度をわずかにランダムシフト
    shift = 1 + random.uniform(-0.01, 0.01)
    img = ImageEnhance.Brightness(img).enhance(shift)

    out = io.BytesIO()
    ext_map = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp'}
    if fmt == 'JPEG':
        img.save(out, format='JPEG', quality=quality)
    elif fmt == 'PNG':
        img.save(out, format='PNG')
    elif fmt == 'WEBP':
        img.save(out, format='WEBP', quality=quality)
    out.seek(0)

    base = os.path.splitext(filename)[0]
    new_name = f"{base}_ps.{ext_map[fmt]}"
    return out, new_name

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/process', methods=['POST'])
def process():
    files = request.files.getlist('images')
    fmt = request.form.get('format', 'JPEG').upper()
    quality = int(request.form.get('quality', 92))
    noise_level = int(request.form.get('noise', 1))

    if not files:
        return 'ファイルがありません', 400

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            if not f.filename:
                continue
            try:
                data = f.read()
                out, new_name = process_image(data, f.filename, fmt, quality, noise_level)
                zf.writestr(new_name, out.read())
            except Exception as e:
                continue

    zip_buffer.seek(0)
    return send_file(
        zip_buffer,
        mimetype='application/zip',
        as_attachment=True,
        download_name='pixshift_output.zip'
    )

if __name__ == '__main__':
    app.run(debug=True)
