$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$voices = @('Microsoft David Desktop','Microsoft Zira Desktop')
$sentences = @('Here are the pickup locations you can choose from.','Wait please, change the pickup location.')
$format = [System.Speech.AudioFormat.SpeechAudioFormatInfo]::new(16000,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($v in 0..1) {
    foreach ($side in 0..1) {
        $synth = [System.Speech.Synthesis.SpeechSynthesizer]::new()
        try {
            $synth.SelectVoice($voices[$v])
            $synth.Rate = 0
            $synth.Volume = 100
            $synth.SetOutputToWaveFile((Join-Path $PSScriptRoot "qa-$v-$side.wav"),$format)
            $synth.Speak($sentences[$side])
        } finally {
            $synth.Dispose()
        }
    }
}
