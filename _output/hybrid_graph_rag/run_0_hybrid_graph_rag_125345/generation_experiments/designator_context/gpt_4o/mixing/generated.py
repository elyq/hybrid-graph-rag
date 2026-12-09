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
        arm: str
        """
        The arm that should be used for mixing.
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

        @with_tree
        def perform(self) -> None:
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()

            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            robot = BulletWorld.robot

            # Get grasp orientation
            grasp = robot_description.grasps.get_orientation_for_grasp(self.grasp)

            # Get the pose of the object
            oTm = object.get_pose()
            object_pose = object.local_transformer.transform_to_object_frame(oTm, object)

            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                self.grasp, object_pose
            )
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")

            # Multiply the orientation to get the correct orientation of the gripper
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

            # Perform the motion to the adjusted pose
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, self.arm).resolve().perform()

            # Perform the mixing motion
            MixingMotion(self.object_designator, self.arm).resolve().perform()

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None

            if self.target_location:
                position = Position(*self.target_location.position_as_list())
                orientation = Quaternion(*self.target_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.position = position.id
                action.orientation = orientation.id
            else:
                action.position = None
                action.orientation = None

            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        resolver=None,
    ):
        super(MixingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0], self.grasps[0])