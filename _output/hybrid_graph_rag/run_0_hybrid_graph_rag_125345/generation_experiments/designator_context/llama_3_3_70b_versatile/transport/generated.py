# pylint: skip-file
# type: ignore

# Generated: TransportAction
# Exemplar: All
# Valid: True

class TransportAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be transported
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        source_location: Pose
        """
        Pose in the world where the object should be picked up from
        """
        target_location: Pose
        """
        Pose in the world at which the object should be placed
        """
        arm: str
        """
        Arm that should be used for transporting the object
        """
        grasp: str
        """
        The grasp that should be used. For example, 'left' or 'right'
        """
        @with_tree
        def perform(self) -> None:
            robot = BulletWorld.robot
            object = self.object_designator.bullet_world_object
            target = self.target_location
            arm = self.arm

            # Transform the target pose to the object frame
            oTm = target.get_pose()
            mTo = object.local_transformer.transform_to_object_frame(oTm, object)

            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                self.grasp, mTo
            )

            # Transform the adjusted pose to the map frame
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")

            # Get the orientation of the object pose by grasp in MAP
            grasp = robot_description.grasps.get_orientation_for_grasp(self.grasp)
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

            # Perform the motion with the adjusted pose
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, arm).resolve().perform()

            # Detach the object from the robot
            tool_frame = robot_description.get_tool_frame(arm)
            robot.detach(object, tool_frame)

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> ORMTransportAction:
            return ORMTransportAction(self.arm, self.object_designator)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> Base:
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
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_locations: List[Pose],
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.target_locations[0], self.arms[0], self.grasps[0])