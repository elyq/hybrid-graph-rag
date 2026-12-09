# Node: achieve_rotation_goal
# ID: achieve_rotation_goal_75fe5646
# Score: 0.7750537497548435
# Source: framework

def achieve_rotation_goal(quat: List[float], tip_link: str, root_link: str) -> MoveResult:
    sync_worlds()
    giskard_wrapper.set_rotation_goal(make_quaternion_stamped(quat), tip_link, root_link)
    return giskard_wrapper.plan_and_execute()