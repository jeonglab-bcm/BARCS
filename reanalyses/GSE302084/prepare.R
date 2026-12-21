#!/usr/bin/env Rscript
# GSE302084 (Hong et al. 2026 Nat Biotechnol, PMID 43040071): builds the
# paper's own gene-level screen tables from Supplementary Table 2 (Jurkat) and
# Supplementary Table 3 (NALM-6), which are two sheets of the same workbook
# (MOESM4, doi:10.1038/s41587-026-03344-5). Both sheets carry the table
# caption on row 1 and the real header ("id", "num", "neg|score", ...,
# "pos|lfc") on row 2, so they are read with skip = 1 and written out as
# plain TSV for compare_results.R, which reads a sheet as-is.
# The count files themselves are served by GEO unchanged and need no work here.
# Usage: Rscript prepare.R <workdir>   (after fetch_geo.R GSE302084)

workdir <- commandArgs(trailingOnly = TRUE)[[1]]
dir.create(file.path(workdir, "paper"), showWarnings = FALSE)

url <- paste0("https://static-content.springer.com/esm/",
              "art%3A10.1038%2Fs41587-026-03344-5/MediaObjects/",
              "41587_2026_3344_MOESM4_ESM.xlsx")
xl <- file.path(workdir, "paper", "41587_2026_3344_MOESM4_ESM.xlsx")
if (!file.exists(xl)) utils::download.file(url, xl, mode = "wb", quiet = TRUE)

sheets <- c(jurkat_gene_summary = "Table S2", nalm6_gene_summary = "Table S3")
for (out in names(sheets)) {
  g <- as.data.frame(suppressMessages(
    readxl::read_excel(xl, sheet = sheets[[out]], skip = 1)))
  stopifnot(identical(names(g)[1:2], c("id", "num")),
            all(c("pos|score", "pos|lfc") %in% names(g)), nrow(g) > 18000)
  for (col in setdiff(names(g), "id")) g[[col]] <- suppressWarnings(as.numeric(g[[col]]))
  utils::write.table(g, file.path(workdir, "paper", paste0(out, ".tsv")),
                     sep = "\t", quote = FALSE, row.names = FALSE, na = "")
}
