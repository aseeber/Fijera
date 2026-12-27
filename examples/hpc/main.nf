nextflow.enable.dsl = 2

params.input_dir      = "data/raw"
params.output_dir     = "results"
params.pattern        = "*.ome.tif,*.tif"
params.output_format  = "ome-zarr"
params.zarr_format    = 3
params.pyramid_levels = 3
params.workers        = 4

process FIJERA_INSPECT {
    tag "${img.baseName}"
    publishDir "${params.output_dir}/inspect", mode: 'copy'

    input:
    path img

    output:
    path "${img.baseName}.inspect.json"

    script:
    """
    fijera --no-prefs --inspect "${img}" --json > "${img.baseName}.inspect.json"
    """
}

process FIJERA_BATCH_FOLDER {
    tag "${input_dir.name}"
    cpus params.workers
    publishDir "${params.output_dir}", mode: 'copy'

    input:
    path input_dir

    output:
    path "out/results.csv"
    path "out/qc_report.html"
    path "out/batch_report.json"

    script:
    """
    mkdir -p out
    fijera --no-prefs \
        --batch-folder "${input_dir}" \
        --pattern "${params.pattern}" \
        --out-dir out \
        --workers ${task.cpus} \
        --output-format "${params.output_format}" \
        --zarr-format ${params.zarr_format} \
        --pyramid-levels ${params.pyramid_levels} \
        --results-csv out/results.csv \
        --qc-report out/qc_report.html \
        --report out/batch_report.json \
        --resume
    """
}

workflow {
    images_ch = Channel.fromPath("${params.input_dir}/*.tif*", checkIfExists: false)
    FIJERA_INSPECT(images_ch)

    input_dir_ch = Channel.fromPath(params.input_dir, type: 'dir')
    FIJERA_BATCH_FOLDER(input_dir_ch)
}
