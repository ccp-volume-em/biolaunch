# Build the whole in-house image family so children reuse their parents' layers.
#
#   cd images && docker buildx bake                 # everything, local
#   REGISTRY=ghcr.io/yourlab docker buildx bake --push
#
# `contexts` wires each child to the *just-built* parent target (not a stale registry
# copy), so a parent change rebuilds children once and every child shares the same
# parent layer digests.  rewrite-timestamp + SOURCE_DATE_EPOCH make unchanged layers
# byte-identical across rebuilds, so registries and clients deduplicate them.

variable "REGISTRY"          { default = "biolaunch" }
variable "TAG"               { default = "latest" }
variable "SOURCE_DATE_EPOCH" { default = "1735689600" }   # 2025-01-01

group "default" {
  targets = ["display", "base", "napari", "napari-torch", "napari-clemreg-empanada"]
}

target "_common" {
  args      = { SOURCE_DATE_EPOCH = "${SOURCE_DATE_EPOCH}" }
  output    = ["type=image,rewrite-timestamp=true"]
  platforms = ["linux/amd64"]
}

target "display" {
  inherits = ["_common"]
  context  = "display"
  tags     = ["${REGISTRY}/biolaunch-display:${TAG}", "localhost/biolaunch-display:latest"]
}

target "base" {
  inherits = ["_common"]
  context  = "base"
  tags     = ["${REGISTRY}/base:${TAG}"]
}

target "napari" {
  inherits = ["_common"]
  context  = "napari"
  target   = "napari"
  contexts = { "biolaunch/base:latest" = "target:base" }
  tags     = ["${REGISTRY}/napari:${TAG}"]
}

target "napari-torch" {
  inherits = ["_common"]
  context  = "napari"
  target   = "napari-torch"
  contexts = { "biolaunch/base:latest" = "target:base" }
  tags     = ["${REGISTRY}/napari-torch:${TAG}"]
}

target "napari-clemreg-empanada" {
  inherits = ["_common"]
  context  = "napari-clemreg-empanada"
  contexts = { "biolaunch/napari-torch:latest" = "target:napari-torch" }
  tags     = ["${REGISTRY}/napari-clemreg-empanada:${TAG}"]
}
