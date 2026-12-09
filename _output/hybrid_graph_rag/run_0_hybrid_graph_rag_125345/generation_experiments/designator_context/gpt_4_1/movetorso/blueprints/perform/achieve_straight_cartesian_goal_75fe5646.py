# Node: achieve_straight_cartesian_goal
# ID: achieve_straight_cartesian_goal_75fe5646
# Score: 0.7391350838317954
# Source: framework

def achieve_straight_cartesian_goal(goal_pose: Pose, tip_link: str,
                                    root_link: str) -> MoveResult:
    sync_worlds()
    giskard_wrapper.set_straight_cart_goal(goal_pose, tip_link, root_link)
    return giskard_wrapper.plan_and_execute()