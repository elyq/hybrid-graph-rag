# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: All
# Valid: True

class CuttingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be cut
        """
        arm: str
        """
        The arm that should be used for cutting
        """
        grasp: str
        """
        The grasp that should be used. For example, 'left' or 'right'
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        
        @with_tree
        def perform(self) -> None:
            # Retrieve the object and robot from designators
            object = self.object_designator.bullet_world_object
            robot = BulletWorld.robot

            # Get the pose of the object
            oTm = object.get_pose()

            # Transform the object pose to the object frame
            mTo = object.local_transformer.transform_to_object_frame(oTm, object)

            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                self.grasp, mTo
            )

            # Transform the adjusted pose to the map frame
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")

            # Get the tool frame for the arm
            gripper_frame = robot.get_link_tf_frame(
                robot_description.get_tool_frame(self.arm)
            )

            # Transform the adjusted pose to the gripper frame
            oTg = object.local_transformer.transform_pose(adjusted_oTm, gripper_frame)

            # Move to the pre-cutting pose
            prepose = object.local_transformer.transform_pose(oTg, "map")
            MoveTCPMotion(prepose, self.arm).resolve().perform()

            # Perform the cutting motion
            CuttingMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()

            return action

    def __init__(self, object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], arms: List[str], grasps: List[str], resolver=None):
        super(CuttingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription.Object = object_designator_description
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

        return self.Action(obj_desig, self.arms[0], self.grasps[0])