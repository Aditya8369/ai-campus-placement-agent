from utils.clipped_jobs_store import ClippedJobsStore


def test_clipped_jobs_save_list_delete():
    store = ClippedJobsStore()
    job = store.save("SWE Intern", "Build APIs in Python", "https://example.com")
    assert len(store.list_all()) == 1
    assert store.delete(job.job_id) is True
    assert store.list_all() == []
