// Turns microphone sound into 16 kHz pieces of about 50 ms.
class Ears extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / 16000;
    this.place = 0; this.sum = 0; this.count = 0;
    this.out = new Float32Array(800); this.n = 0;
  }
  process([input]) {
    const sound = input[0];
    if (!sound) return true;
    for (const s of sound) {
      this.sum += s; this.count += 1; this.place += 1;
      if (this.place < this.step) continue;
      this.place -= this.step;
      this.out[this.n++] = this.sum / this.count;
      this.sum = 0; this.count = 0;
      if (this.n === this.out.length) { this.port.postMessage(this.out.slice()); this.n = 0; }
    }
    return true;
  }
}
registerProcessor('ears', Ears);
