# Build the in-house image family so children reuse their parents' layers.
#
#   cd images && docker buildx bake                       # everything, local
#   cd images && BUILD=1 docker buildx bake --push        # publish (CI: .github/workflows/images.yml)
#
# Processor types: by default each image is built for THIS computer's own type
# (linux/arm64 on Apple Silicon, linux/amd64 on Intel/AMD), which is fast and runs
# natively here. Building for other types too is an advanced option: it emulates
# every build step (much slower) and needs a builder that can store multi-platform
# images (or --push):
#   cd images && PLATFORMS=linux/amd64,linux/arm64 docker buildx bake --push
# CI publishes both, so Apple Silicon and ARM servers run our images natively.
#
# Tags follow the BioContainers convention, <software version>--<build>, and are
# never moved: change the software version or bump BUILD to publish something new.
# `contexts` wires each child to the *just-built* parent target, so every child
# shares the same parent layer digests. rewrite-timestamp + SOURCE_DATE_EPOCH make
# unchanged layers byte-identical across rebuilds, so registries deduplicate them.

variable "REGISTRY"          { default = "quay.io/ccp-volume-em" }
variable "BUILD"             { default = "0" }
variable "SOURCE_DATE_EPOCH" { default = "1735689600" }   # 2025-01-01
variable "PLATFORMS"         { default = "" }   # empty: this computer's own processor type
# Where the base images come from. CI sets mirrors of the same images, because Docker
# Hub limits anonymous downloads per IP address and GitHub's runners share addresses.
variable "UBUNTU"            { default = "ubuntu:24.04" }
variable "MICROMAMBA"        { default = "mambaorg/micromamba:2.0" }

variable "DISPLAY_VERSION"   { default = "0.1.0" }   # the display sidecar's own version
variable "NAPARI_VERSION"    { default = "0.4.18" }
variable "TORCH_VERSION"     { default = "2.4.1" }
variable "CLEMREG_VERSION"   { default = "0.2.1" }
variable "EMPANADA_VERSION"  { default = "1.2" }

group "default" {
  targets = ["display", "base", "napari", "napari-torch", "napari-clemreg-empanada"]
}

target "_common" {
  args      = { SOURCE_DATE_EPOCH = "${SOURCE_DATE_EPOCH}", BUILD = "${BUILD}",
                UBUNTU = "${UBUNTU}", MICROMAMBA = "${MICROMAMBA}" }
  output    = ["type=image,rewrite-timestamp=true"]
  # null leaves the choice to the builder, which picks its own (native) platform.
  platforms = PLATFORMS == "" ? null : split(",", PLATFORMS)
}

target "display" {
  inherits = ["_common"]
  context  = "display"
  args     = { VERSION = "${DISPLAY_VERSION}", BUILD = "${BUILD}" }
  tags     = ["${REGISTRY}/biolaunch-display:${DISPLAY_VERSION}--${BUILD}",
              "localhost/biolaunch-display:latest"]
}

target "base" {
  inherits = ["_common"]
  context  = "base"
  tags     = ["${REGISTRY}/biolaunch-base:ubuntu24.04-py3.11--${BUILD}"]
}

target "napari" {
  inherits = ["_common"]
  context  = "napari"
  target   = "napari"
  args     = { NAPARI_VERSION = "${NAPARI_VERSION}" }
  contexts = { "biolaunch/base:latest" = "target:base" }
  tags     = ["${REGISTRY}/napari:${NAPARI_VERSION}--${BUILD}"]
}

target "napari-torch" {
  inherits = ["_common"]
  context  = "napari"
  target   = "napari-torch"
  args     = { NAPARI_VERSION = "${NAPARI_VERSION}", TORCH_VERSION = "${TORCH_VERSION}" }
  contexts = { "biolaunch/base:latest" = "target:base" }
  tags     = ["${REGISTRY}/napari-torch:${NAPARI_VERSION}-torch${TORCH_VERSION}--${BUILD}"]
}

target "napari-clemreg-empanada" {
  inherits = ["_common"]
  context  = "napari-clemreg-empanada"
  args     = { CLEMREG_VERSION = "${CLEMREG_VERSION}", EMPANADA_VERSION = "${EMPANADA_VERSION}" }
  contexts = { "biolaunch/napari-torch:latest" = "target:napari-torch" }
  tags     = ["${REGISTRY}/napari-clemreg-empanada:${NAPARI_VERSION}--${BUILD}"]
}
