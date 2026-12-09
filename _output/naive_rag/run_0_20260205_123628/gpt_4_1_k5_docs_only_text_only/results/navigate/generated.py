class navigateAction(ActionDesignatorDescription):
    """Description of the action to navigate to the end of the hallway."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Any  # Should be a pose or location descriptor

        @with_tree
        def perform(self) -> Any:
            # Use the NavigateMotion to move to the target location
            return NavigateMotion(self.target_location).resolve().perform()

        def to_sql(self) -> ORMnavigateAction:
            return ORMnavigateAction(
                target_location=self.target_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, target_location, resolver=None):
        super(navigateAction, self).__init__(resolver)
        self.target_location = target_location

    def ground(self) -> Action:
        return self.Action(self.target_location.resolve())

    def __iter__(self):
        yield self.target_location