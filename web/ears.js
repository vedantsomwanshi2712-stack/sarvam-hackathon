// Listens to the microphone and cuts speech into short clips at natural pauses.
//
// A pause only decides where one clip ends and the next begins. It NEVER ends
// the person's turn. Silence is not sent anywhere, so long pauses cost nothing.
const RATE = 16000;
const PIECE = 0.05; // seconds in each piece from the worklet
const PAUSE = 0.9; // quiet time that closes a clip
const LONGEST = 24; // Saaras takes 30 seconds at most
const BEFORE = 0.45; // sound kept from just before speech, so soft first sounds survive

export class Ears {
  /** onClip(wavBlob) for each stretch of speech, onLevel(0..1) for the meter. */
  constructor(context, { onClip, onLevel }) {
    Object.assign(this, { context, onClip, onLevel, on: false, floor: 0.004 });
  }

  async start() {
    this.on = true;
    this.reset();
    this.heard = false;
    this.all = [];
    await this.open();
  }

  /** Ask for the microphone. Nothing is heard until start(). Asking again while the browser waits for an answer is fine. */
  open() {
    this.opening ??= this.connect().catch((e) => { this.opening = null; throw e; });
    return this.opening;
  }

  async connect() {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    if (this.released) { // the interview ended while the browser was asking
      stream.getTracks().forEach((t) => t.stop());
      throw new Error('released');
    }
    this.stream = stream;
    await this.context.audioWorklet.addModule('ears-worklet.js');
    this.node = new AudioWorkletNode(this.context, 'ears');
    this.context.createMediaStreamSource(this.stream).connect(this.node);
    this.node.port.onmessage = (e) => this.on && this.hear(e.data);
  }

  reset() { this.pieces = []; this.talking = false; this.quiet = 0; }

  hear(piece) {
    const loud = Math.sqrt(piece.reduce((a, s) => a + s * s, 0) / piece.length);
    // follow the room: fall fast to quiet, rise slowly with steady noise
    this.floor = Math.max(0.0015, loud < this.floor ? this.floor * 0.8 + loud * 0.2 : this.floor * 0.997 + loud * 0.003);
    this.onLevel(Math.min(1, loud * 9));
    const speech = loud > Math.max(0.006, this.floor * 2.4);
    this.pieces.push({ piece, loud });
    this.all.push({ piece, loud });
    if (this.all.length > 28 / PIECE) this.all.shift();

    if (speech) { this.talking = true; this.heard = true; this.quiet = 0; } else this.quiet += PIECE;
    if (!this.talking) {
      while (this.pieces.length > BEFORE / PIECE) this.pieces.shift();
    } else if (this.quiet >= PAUSE) {
      this.send(this.pieces);
      this.reset();
    } else if (this.pieces.length >= LONGEST / PIECE) {
      // still talking: cut at the quietest moment of the last few seconds
      const from = this.pieces.length - 4 / PIECE;
      let at = from;
      for (let i = from; i < this.pieces.length; i++) if (this.pieces[i].loud < this.pieces[at].loud) at = i;
      const rest = this.pieces.splice(at);
      this.send(this.pieces);
      this.pieces = rest;
    }
  }

  /** Stop listening and send whatever is left. */
  stop() {
    if (!this.on) return;
    this.on = false;
    this.onLevel(0);
    if (this.talking) this.send(this.pieces);
    // a very soft voice may never pass the speech level, so send the sound anyway
    else if (!this.heard && this.all.length > 1 / PIECE) this.send(this.all);
    this.reset();
  }

  /** Turn the microphone off for good. A new Ears is needed after this. */
  release() {
    this.on = false;
    this.released = true;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.node?.disconnect();
    this.node = this.stream = this.opening = null;
  }

  send(pieces) {
    const data = new DataView(new ArrayBuffer(44 + pieces.length * pieces[0].piece.length * 2));
    const word = (at, s) => [...s].forEach((c, i) => data.setUint8(at + i, c.charCodeAt(0)));
    const bytes = data.byteLength - 44;
    word(0, 'RIFF'); data.setUint32(4, 36 + bytes, true); word(8, 'WAVEfmt ');
    data.setUint32(16, 16, true); data.setUint16(20, 1, true); data.setUint16(22, 1, true);
    data.setUint32(24, RATE, true); data.setUint32(28, RATE * 2, true);
    data.setUint16(32, 2, true); data.setUint16(34, 16, true); word(36, 'data'); data.setUint32(40, bytes, true);
    let at = 44;
    for (const { piece } of pieces) for (const s of piece) { data.setInt16(at, Math.max(-1, Math.min(1, s)) * 32767, true); at += 2; }
    this.onClip(new Blob([data], { type: 'audio/wav' }));
  }
}
