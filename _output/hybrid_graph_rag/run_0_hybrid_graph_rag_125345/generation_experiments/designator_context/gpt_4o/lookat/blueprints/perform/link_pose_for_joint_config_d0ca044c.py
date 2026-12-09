# Node: link_pose_for_joint_config
# ID: link_pose_for_joint_config_d0ca044c
# Score: 0.7762512102957475
# Source: framework

def link_pose_for_joint_config(object: Object, joint_config: Dict[str, float], link_name: str) -> Pose:
    shadow_object = BulletWorld.current_bullet_world.get_shadow_object(object)
    with Use_shadow_world():
        for joint, pose in joint_config.items():
            shadow_object.set_joint_state(joint, pose)
        return shadow_object.get_link_pose(link_name)