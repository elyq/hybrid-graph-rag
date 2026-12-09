# Node: achieve_open_container_goal
# ID: achieve_open_container_goal_75fe5646
# Score: 0.6933241174262439
# Source: framework

def achieve_open_container_goal(tip_link: str, environment_link: str) -> MoveResult:
    sync_worlds()
    giskard_wrapper.set_open_container_goal(tip_link, environment_link)
    return giskard_wrapper.plan_and_execute()