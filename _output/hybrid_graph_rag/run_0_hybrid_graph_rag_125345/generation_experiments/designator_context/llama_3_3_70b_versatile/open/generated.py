# pylint: skip-file
# type: ignore

# Generated: OpenAction
# Exemplar: All
# Valid: True

class OpenAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be opened
        """
        object_part: ObjectPart.Object
        """
        Object part that should be opened
        """
        arm: str
        """
        Arm that should be used for opening
        """
        grasp: str
        """
        The grasp that should be used for opening. For example, 'left' or 'right'
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()
        def to_sql(self) -> Base:
            return ORMOpenAction(self.arm, self.object_designator)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting open action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        resolver=None,
    ):
        super(OpenAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, None, self.arms[0], None, None)