# pylint: skip-file
# type: ignore

# Generated: PickUpAction
# Exemplar: All
# Valid: True

class PickUpAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be picked up.
        """
        arm: str
        """
        Arm that should be used to pick up the object.
        """
        grasp: str
        """
        The grasp that should be used for picking up the object.
        """
        
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(
                gripper=self.arm, motion="open"
            ).resolve().perform()
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            MoveGripperMotion(
                gripper=self.arm, motion="close"
            ).resolve().perform()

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

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super(PickUpAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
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