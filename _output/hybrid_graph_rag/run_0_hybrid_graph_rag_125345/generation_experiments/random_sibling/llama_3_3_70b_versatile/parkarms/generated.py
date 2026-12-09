# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: PickUpAction
# Valid: True

class ParkArmsAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: str
        """
        
        The arm that should be parked
        
        """
        parked_arm_position: str
        """
        
        The position in which the arm should be parked
        
        """
        parking_location: str
        """
        
        The location where the arm should be parked. For example, 'home' or 'rest'
        
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        
        """
        @with_tree
        def perform(self) -> None:
            robot = BulletWorld.robot
            # prepose depending on the gripper 
            for arm in ["left", "right"]:
                gripper_frame = robot.get_link_tf_frame(
                    robot_description.get_tool_frame(arm)
                )
                park_pose = robot_description.get_park_pose(arm)
                park_pose_in_map = object.local_transformer.transform_pose(
                    park_pose, "map"
                )
                BulletWorld.current_bullet_world.add_vis_axis(park_pose_in_map)
                MoveTCPMotion(park_pose_in_map, arm).resolve().perform()
        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction()
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator
            if self.parked_arm_position:
                od = self.parked_arm_position.insert(
                    session,
                )
                action.parked_arm_position = od.id
            else:
                action.parked_arm_position = None

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        arms: List[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.arms[0], "parked", "home")