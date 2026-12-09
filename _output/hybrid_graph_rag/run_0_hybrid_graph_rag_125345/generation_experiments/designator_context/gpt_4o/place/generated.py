# pylint: skip-file
# type: ignore

# Generated: PlaceAction
# Exemplar: All
# Valid: True

class PlaceAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be placed
        """
        arm: str
        """
        The arm that should be used for placing the object
        """
        place_location: Pose
        """
        The location where the object should be placed, given as 6D pose
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            # Retrieve the object and target pose from designators
            object = self.object_designator.bullet_world_object
            target_pose = self.place_location

            # Transform the target pose to the gripper frame
            robot = BulletWorld.robot
            gripper_frame = robot.get_link_tf_frame(
                robot_description.get_tool_frame(self.arm)
            )
            target_in_gripper_frame = object.local_transformer.transform_pose(
                target_pose, gripper_frame
            )

            # Adjust the target pose for placing
            target_in_gripper_frame.pose.position.z += 0.1
            preplace_pose = object.local_transformer.transform_pose(
                target_in_gripper_frame, "map"
            )

            # Perform the motion to the preplace pose
            BulletWorld.current_bullet_world.add_vis_axis(preplace_pose)
            MoveTCPMotion(preplace_pose, self.arm).resolve().perform()

            # Perform the motion to the target pose and open gripper
            BulletWorld.current_bullet_world.add_vis_axis(target_pose)
            MoveTCPMotion(target_pose, self.arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()

            # Detach the object from the robot
            robot.detach(object)

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> ORMPlaceAction:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator
            if self.object_at_execution:
                od = self.object_at_execution.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()

            return action

    def __init__(self, object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], arms: List[str], grasps: List[str], resolver=None):
        super().__init__(resolver)
        self.object_designator_description = object_designator_description
        self.arms = arms
        self.grasps = grasps

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.target, self.arms[0])