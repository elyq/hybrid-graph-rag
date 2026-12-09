# Node: grasp_pose
# ID: grasp_pose_a831dd79
# Score: 0.8336311834037684
# Source: framework

def grasp_pose(object_iri: str) -> List[float]:
    query = f"""
    kb_call(has_grasp_point({atom(object_iri)}, GraspPointName)),
    mem_tf_get(GraspPointName, world, Pos, Ori)
    """
    res = once(query)
    pos = res["Pos"]
    ori = res["Ori"]
    return pos + ori