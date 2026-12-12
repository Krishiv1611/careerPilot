from . import ashby, greenhouse, lever, smartrecruiters, workable


adapters = {
    "ashby": ashby.fetch,
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "smartrecruiters": smartrecruiters.fetch,
    "workable": workable.fetch,
}
