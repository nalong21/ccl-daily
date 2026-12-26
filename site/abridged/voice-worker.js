import { KokoroTTS } from 'https://cdn.jsdelivr.net/npm/kokoro-js@1.2.1/dist/kokoro.web.js';

var ttsPromise = null;

function load() {
  if (!ttsPromise) {
    ttsPromise = KokoroTTS.from_pretrained('onnx-community/Kokoro-82M-v1.0-ONNX', {
      dtype: 'q8',
      device: 'wasm'
    });
  }
  return ttsPromise;
}

self.onmessage = async function (event) {
  var id = event.data.id;
  try {
    var tts = await load();
    var audio = await tts.generate(event.data.text, { voice: 'af_heart' });
    var samples = audio.audio;
    self.postMessage({ id: id, samples: samples, rate: audio.sampling_rate }, [samples.buffer]);
  } catch (err) {
    self.postMessage({ id: id, error: String(err && err.message ? err.message : err) });
  }
};
