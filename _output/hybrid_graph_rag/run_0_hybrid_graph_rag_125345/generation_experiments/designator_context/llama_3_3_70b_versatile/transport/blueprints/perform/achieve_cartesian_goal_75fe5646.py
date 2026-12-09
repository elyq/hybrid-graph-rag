# Node: achieve_cartesian_goal
# ID: achieve_cartesian_goal_75fe5646
# Score: 0.7278742818829085
# Source: framework

def achieve_cartesian_goal(goal_pose: Pose, tip_link: str, root_link: str) -> MoveResult:
    sync_worlds()
    giskard_wrapper.set_cart_goal(goal_pose, tip_link, root_link)
    return giskard_wrapper.plan_and_execute()