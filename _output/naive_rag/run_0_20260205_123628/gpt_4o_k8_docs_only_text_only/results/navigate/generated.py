class navigateAction(ActionDesignatorDescription):
    """Description of the action to navigate to the end of the hallway."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: List[float]

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes to perform the navigation
            NavigateMotion(self.target_location).resolve().perform()

        def to_sql(self) -> ORMnavigateAction:
            return ORMnavigateAction(
                target_location=self.target_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORM class
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, target_location_description: List[float], resolver=None):
        super(navigateAction, self).__init__(resolver)
        self.target_location_description = target_location_description

    def ground(self) -> Action:
        return self.Action(self.target_location_description.resolve())

    def __iter__(self):
        yield self.target_location_description