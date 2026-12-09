class navigateAction(ActionDesignatorDescription):
    """Description of the action to navigate to the end of the hallway."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: PoseStamped

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(self.target_location).resolve().perform()

        def to_sql(self) -> ORMnavigateAction:
            return ORMnavigateAction(
                target_location=self.target_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, target_location_description: PoseStamped, resolver=None):
        super(navigateAction, self).__init__(resolver)
        self.target_location_description = target_location_description

    def ground(self) -> Action:
        return self.Action(self.target_location_description.resolve())

    def __iter__(self):
         yield self.target_location_description