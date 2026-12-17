# Volume Segmantics

[Volume Segmantics](https://github.com/rosalindfranklininstitute/volume-segmantics)
trains 2D U-Net-style neural networks to segment 3D volumes, and applies them. You give
it a volume and a partly labelled example. It slices the data in several directions,
trains a network on those slices, and then predicts a full 3D segmentation, combining
the predictions from each direction.

It is a **command-line tool**, with no window.

## At a glance

| | |
| --- | --- |
| In biolaunch | **Volume Segmantics** (`volume-segmantics`) |
| Version | 0.4.0 (beta) |
| Image | `quay.io/rosalindfranklininstitute/volume-segmantics:latest` |
| Processor types | Intel/AMD only |
| GPU | **Required**: an NVIDIA card with driver 525 or newer. Large training runs may need 40 GB of GPU memory |
| Memory | At least 16 GB |
| Ways to open it | No window (a command), or **JupyterLab** |

## Running it

Volume Segmantics has two commands: `model-train-2d` trains a network, and
`model-predict-2d` applies it to a volume.

**Training:**

```bash
biolaunch run volume-segmantics \
    --ro ~/em/HeLa-01=em --work ~/results/vs -- \
    model-train-2d --data /data/em/volume.h5 --labels /data/em/labels.h5
```

**Prediction:**

```bash
biolaunch run volume-segmantics \
    --ro ~/em/HeLa-01=em --work ~/results/vs -- \
    model-predict-2d /work/my_model.pytorch /data/em/volume.h5
```

The `=em` after a folder names where it appears in the container (`/data/em`).
Volume Segmantics writes its settings, models and outputs to the folder it runs in,
which is `/work`, your results folder. Its documentation lists the options for each
command and the settings files it reads.

**In the app:** **Tools → Volume Segmantics → Open…**, add your data, type the command
in **More options → Command**, and **Launch**. Watch progress with **Running → Show
log**.

**In JupyterLab:** choose *JupyterLab* under **Show it** (`--mode jupyter`), then use a
terminal in JupyterLab to run the commands, or Volume Segmantics' Python API in a
notebook.

## Tips

- **Run it where the GPU is.** Training needs an NVIDIA GPU: a workstation or the
  cluster. On a cluster, request a GPU in your job (`--gres=gpu:1`) and run the command
  with no window; see [Usage → HPC](../usage.md#on-an-hpc-cluster).
- **Shared memory.** PyTorch needs a lot of shared memory to load data quickly.
  With Podman and Docker, biolaunch gives this container 16 GB of it, safely,
  instead of the `--ipc=host` the upstream instructions suggest. (Apptainer uses the
  computer's own shared memory.)
- **Start small.** Try a short training run on a cropped volume first, to check the
  labels and settings, before a long run on the full data.
- **Keep the model with the results.** The trained model in `/work` and the launch
  record next to it are what you need to repeat or cite the segmentation.

## Known issues

- **Not usable on a Mac**: there's no NVIDIA GPU, and the GPU can't be used under
  emulation. biolaunch warns that the GPU features *will not work*.

## Learn more

- RFI container page: [Volume Segmantics](https://rosalindfranklininstitute.github.io/volume-em-container-documentation/software/volume-segmantics/)
- [Volume Segmantics on GitHub](https://github.com/rosalindfranklininstitute/volume-segmantics),
  with its full documentation
