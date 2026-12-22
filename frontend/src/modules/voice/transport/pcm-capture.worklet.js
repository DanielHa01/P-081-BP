class PcmCapture extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.frame = new ArrayBuffer(640);
    this.samples = new DataView(this.frame);
    this.cursor = 0;
    this.liveRelay = options?.processorOptions?.liveRelay === true;
    this.canPost = true;
    this.timing = options?.processorOptions?.timing === true;
    this.frameStart = 0;
    if (this.liveRelay) this.port.onmessage = () => { this.canPost = true; };
  }

  process(inputs) {
    const channel = inputs[0]?.[0];
    if (!channel) return true;
    for (let index = 0; index < channel.length; index++) {
      if (this.timing && this.cursor === 0) this.frameStart = (currentFrame + index) / sampleRate;
      const value = channel[index];
      const clamped = Math.max(-1, Math.min(1, value));
      this.samples.setInt16(this.cursor * 2, Math.round(clamped * (clamped < 0 ? 32768 : 32767)), true);
      this.cursor++;
      if (this.cursor === 320) {
        // A busy page can retain only one relay message. Keep sampling and overwrite
        // the scratch frame while unacknowledged audio is on the message port.
        if (!this.liveRelay || this.canPost) {
          if (this.liveRelay) {
            this.canPost = false;
            this.port.postMessage({ pcm: this.frame, capturedAt: currentTime }, [this.frame]);
          } else if (this.timing) {
            this.port.postMessage({ pcm: this.frame, capturedAt: this.frameStart }, [this.frame]);
          } else this.port.postMessage(this.frame, [this.frame]);
          this.frame = new ArrayBuffer(640);
          this.samples = new DataView(this.frame);
        }
        this.cursor = 0;
      }
    }
    return true;
  }
}

registerProcessor('gsm08-pcm-capture', PcmCapture);
