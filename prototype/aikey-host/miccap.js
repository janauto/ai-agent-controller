// 从 Held-key microphone 取流。语音处理全关，否则系统降噪和自动增益会改掉“全零”这个判据。
const MIC_NAME = 'Held-key microphone';

async function findMic() {
  let list = await navigator.mediaDevices.enumerateDevices();
  if (!list.some((d) => d.kind === 'audioinput' && d.label)) {
    // 没授权时看不到设备名：申请一次权限后马上关掉，不读数据
    const s = await navigator.mediaDevices.getUserMedia({ audio: true });
    s.getTracks().forEach((t) => t.stop());
    list = await navigator.mediaDevices.enumerateDevices();
  }
  const mic = list.find((d) => d.kind === 'audioinput' && d.label.includes(MIC_NAME));
  if (!mic) throw new Error(`系统里没有 ${MIC_NAME}：确认烧的是带音频的联调档`);
  return mic.deviceId;
}

export async function openMic() {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error('这个页面不能取麦克风，请从 http://127.0.0.1 打开');
  let stream;
  try {
    const deviceId = await findMic();
    stream = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: { exact: deviceId }, echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
  } catch (err) {
    if (err.name === 'NotAllowedError') throw new Error('麦克风权限被拒绝：在地址栏左边的站点设置里允许后再试');
    throw err;
  }
  const ctx = new AudioContext({ sampleRate: 16000 });
  await ctx.resume();
  const src = ctx.createMediaStreamSource(stream);
  const proc = ctx.createScriptProcessor(1024, 1, 1); // 台架工具，主线程处理够用
  const sink = ctx.createGain(); sink.gain.value = 0;  // 不外放，免得啸叫
  const cap = {
    onBlock: null,
    async close() { proc.onaudioprocess = null; src.disconnect(); proc.disconnect(); sink.disconnect(); stream.getTracks().forEach((t) => t.stop()); await ctx.close(); },
  };
  proc.onaudioprocess = (e) => cap.onBlock?.(new Float32Array(e.inputBuffer.getChannelData(0)));
  src.connect(proc); proc.connect(sink); sink.connect(ctx.destination);
  return cap;
}
