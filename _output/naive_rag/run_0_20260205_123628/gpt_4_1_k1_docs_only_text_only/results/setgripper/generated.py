class setgripperAction(ActionDesignatorDescription):
    """ActionDesignator to set the gripper to a specified state (e.g., open or closed)."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper_state: str  # e.g., "open" or "closed"

        @with_tree
        def perform(self) -> Any:
            if self.gripper_state == "open":
                return OpeningMotion().resolve().perform()
            elif self.gripper_state == "closed":
                return ClosingMotion().resolve().perform()
            else:
                raise ValueError(f"Unknown gripper state: {self.gripper_state}")

        def to_sql(self) -> ORMsetgripperAction:
            return ORMsetgripperAction(
                gripper_state=self.gripper_state,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_obj = self.to_sql()
            session.add(orm_obj)
            session.commit()
            return orm_obj

    def __init__(self, gripper_state: str, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.gripper_state = gripper_state

    def ground(self) -> Action:
        return self.Action(self.gripper_state)

    def __iter__(self):
        yield self.gripper_state