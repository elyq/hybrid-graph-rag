# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: All
# Valid: True

class MixingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be mixed.
        """
        container: ObjectDesignatorDescription.Object
        """
        Object designator describing the container in which the object should be mixed.
        """
        arm: str
        """
        Arm that should be used for mixing.
        """
        tool: str
        """
        The tool to mix with.
        """
        technique: str
        """
        Technique used to mix the object.
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        position: float
        """
        Target position of the torso joint
        """
        @with_tree
        def perform(self) -> None:
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()

            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            robot = BulletWorld.robot

            # Get grasp orientation and target pose
            grasp = robot_description.grasps.get_orientation_for_grasp(self.grasp)
            oTm = object.get_pose()
            mTo = object.local_transformer.transform_to_object_frame(oTm, object)

            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                self.grasp, mTo
            )

            # Transform the adjusted pose to the map frame
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")

            # multiplying the orientation therefore "rotating" it, to get the correct orientation of the gripper
            ori = multiply_quaternions(
                [
                    adjusted_oTm.orientation.x,
                    adjusted_oTm.orientation.y,
                    adjusted_oTm.orientation.z,
                    adjusted_oTm.orientation.w,
                ],
                grasp,
            )

            # Set the orientation of the object pose by grasp in MAP
            adjusted_oTm.orientation.x = ori[0]
            adjusted_oTm.orientation.y = ori[1]
            adjusted_oTm.orientation.z = ori[2]
            adjusted_oTm.orientation.w = ori[3]

            # Perform the motion with the adjusted pose -> actual mixing and close gripper
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, self.arm).resolve().perform()
            MixingMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self):
            return ORMMixingAction(self.arm, self.container)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        mixing_locations: List[Pose],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms
        self.mixing_locations: List[Pose] = mixing_locations

    def ground(self) -> Action:
        return self.Action(self.object_designator_description, None, None, None, None, None, None, 0.0)

    def __iter__(self):
        pass