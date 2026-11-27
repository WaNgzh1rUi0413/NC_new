# Rasterize only the named SVGs, not the contents of an output directory.
args <- commandArgs(trailingOnly = TRUE)
if (!length(args)) stop("Expected one or more absolute SVG paths")
for (f in args) {
  if (!file.exists(f) || !endsWith(f, ".svg")) stop("Missing SVG: ", f)
  rsvg::rsvg_png(f, sub("\\.svg$", ".png", f), width = 3600)
}
