from ridgehub.hpc import JobSpec, submit, write_array_job


def test_array_script_and_chunks(tmp_path):
    items = [f"C{'C' * i}O smi_{i}" for i in range(530)]
    spec = JobSpec(name="descriptors", command="python -m ridgehub.descriptors $CHUNK", chunk_size=250)
    script = write_array_job(spec, items, tmp_path)
    text = script.read_text()
    assert "#SBATCH --array=0-2%20" in text          # 530 items / 250 -> 3 chunks
    assert "--cpus-per-task=4" in text and "conda activate cheminf" in text
    assert len(list((tmp_path / "chunks").glob("*.smi"))) == 3
    assert len((tmp_path / "chunks" / "chunk_0002.smi").read_text().strip().splitlines()) == 30
    assert submit(script, dry_run=True).startswith("DRY-RUN")


def test_single_chunk_when_small(tmp_path):
    script = write_array_job(JobSpec("x", "echo $CHUNK"), ["CCO"], tmp_path)
    assert "#SBATCH --array=0-0%20" in script.read_text()
