class navigateAction(ActionDesignatorDescription):
    """Description of the action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: List[float]

        @with_tree
        def perform(self) -> Any:
            # TODO
            # Call appropriate Motion classes like: SomeMotion(...).resolve().perform()
            NavigateMotion(self.target_location).resolve().perform()

        def to_sql(self) -> ORMnavigateAction:
            # TODO
            return ORMnavigateAction(
                target_location=self.target_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # TODO: insert into DB through ORMClass
            pass

    def __init__(self, target_location: List[float], resolver=None):
        super(navigateAction, self).__init__(resolver)
        self.target_location = target_location

    def ground(self) -> Action:
        return self.Action(self.target_location.resolve())

    def __iter__(self):
        yield self.target_location