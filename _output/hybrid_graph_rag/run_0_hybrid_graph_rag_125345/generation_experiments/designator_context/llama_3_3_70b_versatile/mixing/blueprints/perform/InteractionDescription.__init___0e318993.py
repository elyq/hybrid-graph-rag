# Node: InteractionDescription.__init__
# ID: InteractionDescription.__init___0e318993
# Score: 0.6828761170108972
# Source: framework

    def __init__(self, chain_description: ChainDescription, eef_link: str):
        tmp = deepcopy(chain_description)
        super().__init__(tmp.name, tmp.joints, tmp.links, base_link=tmp.base_link,
                         static_joint_states=tmp.static_joint_states)
        self.chain_description: ChainDescription = tmp
        self.eef_link: str = eef_link