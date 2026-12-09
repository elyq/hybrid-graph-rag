class setgripperAction(ActionDesignatorDescription):
    """ActionDesignator for setting the gripper state."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper_state: str  # e.g., "open" or "closed"

        @with_tree
        def perform(self) -> Any:
            # Assuming there is a SetGripperMotion that takes a state argument
            SetGripperMotion(self.gripper_state).resolve().perform()

        def to_sql(self) -> ORMsetgripperAction:
            return ORMsetgripperAction(
                gripper_state=self.gripper_state,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, gripper_state_description, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.gripper_state_description = gripper_state_description

    def ground(self) -> Action:
        return self.Action(self.gripper_state_description.resolve())

    def __iter__(self):
        yield self.gripper_state_description