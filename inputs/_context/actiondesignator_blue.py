# pylint: disable=all
# type: ignore
class {{ACTIONNAME}}Action(ActionDesignatorDescription):
    """
    Designator representing a {{ACTIONNAME}} plan.

    TODO{*}:
    :param {{PARAMETER}}: {{PARAMETER-SDESCRIPTION}}
    ...
    **
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Action class for the {{ACTIONNAME}} action.
        """

        # TODO: PUT WITH ACTUAL ATTRIBUTES HERE

        @with_tree
        def perform(self) -> None:
            """
            Perform the {{ACTIONNAME}} action.
            """
            # TODO: Implement the actual {{ACTIONNAME}}Action logic here

        def to_sql(self) -> ORM{{ACTIONNAME}}Action:
            """
            Convert the action to a corresponding SQL representation for storage.
            """
            return ORM{{ACTIONNAME}}Action(self.arm, self.grasp)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORM{{ACTIONNAME}}Action:
            """
            Insert the {{ACTIONNAME}} action into the database session.
            """

            action = super().insert(session)
            # TODO::OPTIONAL: add additional logic for inserting {{ACTIONNAME}} action, ELSE remove this comment

            session.add(action)
            session.commit()

            return action

    def __init__(
        self, # TODO: Add all necessary parameters for {{ACTIONNAME}} HERE
    ):
        """
        # TODO: describe parameters of {{ACTIONNAME}} as docstring
        """

        super({{ACTIONNAME}}Action, self).__init__(resolver)

        # TODO: initialize all necessary attributes for {{ACTIONNAME}} HERE

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry in the list of possible targets

        :return: A performable designator
        """

        # TODO: Implement `grounding logic` of {{ACTIONNAME}} here
