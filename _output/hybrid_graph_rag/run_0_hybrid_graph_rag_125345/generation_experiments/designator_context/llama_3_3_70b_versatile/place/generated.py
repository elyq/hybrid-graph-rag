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
        object_pose: Pose
        """
        The target pose at which the object should be placed
        """
        arm: str
        """
        The arm that should be used for placing
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        @with_tree
        def perform(self) -> None:
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            robot = BulletWorld.robot
            arm = self.arm

            # Get target pose
            target_pose = self.object_pose

            # Transform the target pose to the object frame, basically the origin of the object frame
            mTo = object.local_transformer.transform_to_object_frame(target_pose, object)

            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                None, mTo
            )

            # Transform the adjusted pose to the map frame
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")

            # Get the gripper frame
            gripper_frame = robot.get_link_tf_frame(
                robot_description.get_tool_frame(arm)
            )

            # First rotate the gripper, so the further calculations makes sense
            tmp_for_rotate_pose = object.local_transformer.transform_pose(
                adjusted_oTm, gripper_frame
            )
            tmp_for_rotate_pose.pose.position.x = 0
            tmp_for_rotate_pose.pose.position.y = 0
            tmp_for_rotate_pose.pose.position.z = -0.1
            gripper_rotate_pose = object.local_transformer.transform_pose(
                tmp_for_rotate_pose, "map"
            )

            # Perform Gripper Rotate
            MoveTCPMotion(gripper_rotate_pose, arm).resolve().perform()

            oTg = object.local_transformer.transform_pose(adjusted_oTm, gripper_frame)
            oTg.pose.position.x -= 0.1  # in x since this is how the gripper is oriented
            prepose = object.local_transformer.transform_pose(oTg, "map")

            # Perform the motion with the prepose and open gripper
            MoveTCPMotion(prepose, arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=arm).resolve().perform()

            # Perform the motion with the adjusted pose -> actual place and open gripper
            MoveTCPMotion(adjusted_oTm, arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=arm).resolve().perform()

            # Detach object
            robot.detach(object)

        def to_sql(self) -> Base:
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

            # initialize position and orientation
            position = Position(*self.object_pose.position_as_list())
            orientation = Quaternion(*self.object_pose.orientation_as_list())

            # add those to the database and get the primary keys
            session.add(position)
            session.add(orientation)
            session.commit()

            # set foreign keys
            action.position = position.id
            action.orientation = orientation.id

            session.add(action)
            session.commit()

            return action

    def __init__(self, object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], target_pose: Pose, arm: str, resolver=None):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.target_pose: Pose = target_pose
        self.arm: str = arm

    def ground(self) -> Action:
        object_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        target_location = self.target_pose
        arm = self.arm

        return self.Action(object_desig, target_location, arm)