args <- base::commandArgs(trailingOnly = TRUE)
if (!length(args)) stop("Expected an R panel script path")
target <- normalizePath(args[[1]], winslash = "/", mustWork = TRUE)
script_args <- args[-1]
original_args <- base::commandArgs(FALSE)
commandArgs <- function(trailingOnly = FALSE) {
  if (trailingOnly) return(script_args)
  c(original_args[!grepl("^--file=", original_args)], paste0("--file=", target))
}
invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))
source(target, encoding = "UTF-8", chdir = FALSE)
