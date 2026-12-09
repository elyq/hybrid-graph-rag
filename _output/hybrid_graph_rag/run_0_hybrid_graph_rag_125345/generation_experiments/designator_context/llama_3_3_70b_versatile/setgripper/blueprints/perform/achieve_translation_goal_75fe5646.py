# Node: achieve_translation_goal
# ID: achieve_translation_goal_75fe5646
# Score: 0.7201517034430212
# Source: framework

def achieve_translation_goal(goal_point: List[float], tip_link: str, root_link: str) -> MoveResult:
    sync_worlds()
    giskard_wrapper.set_translation_goal(make_point_stamped(goal_point), tip_link, root_link)
    return giskard_wrapper.plan_and_execute()