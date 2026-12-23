# AI models for ART's smart masks

ART's **Select subject / Select background** buttons need a neural-network
model in ONNX format. No model is shipped with ART (they are large and have
their own licences), so download one and drop the `.onnx` file into either:

* this folder (`<ART data dir>/ai/models`), or
* your personal folder: `<ART user config dir>/ai-models`
  (e.g. `~/.config/ART/ai-models` on Linux).

Models are tried in the order listed in `models.json`; the first one found
is used. The ones configured out of the box are general "salient object"
(foreground) segmentation networks of the U^2-Net / IS-Net family:

| file                     | notes                                   |
|--------------------------|-----------------------------------------|
| `isnet-general-use.onnx` | best quality, slower (1024 px input)    |
| `u2net.onnx`             | good quality, fast (320 px input)       |
| `silueta.onnx`           | small and fast                          |
| `u2netp.onnx`            | smallest, lowest quality                |

These files are distributed, among others, with the *rembg* project
(https://github.com/danielgatis/rembg). Check the licence of whichever model
you download before using or redistributing it.

## Sky

**Select sky** works out of the box without any model, using a built-in
classical detector (colour, smoothness and connection to the top of the
frame). For tougher skies you can add a binary sky-segmentation network as
`sky.onnx`; it must take an RGB image and return a single-channel sky
probability map (adjust its entry in `models.json` if it expects different
normalisation).

## Adding your own model

Create a `models.json` next to your model (in the user folder) with the same
structure as the one in this folder:

```json
{
  "subject": [
    { "file": "my-model.onnx", "size": 512,
      "mean": [0.485, 0.456, 0.406], "std": [0.229, 0.224, 0.225],
      "norm": "255", "minmax": false, "sigmoid": true }
  ]
}
```

Fields: `size` (network input size, ignored when the model has a fixed input
size), `mean`/`std` (input normalisation), `norm` (`"max"`: divide by the
largest pixel value, `"255"`: divide by 255), `sigmoid` (apply a sigmoid to
the output), `minmax` (rescale the output to 0..1), `output` and `channel`
(which output / channel holds the mask).
