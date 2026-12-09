# Node: CuttingActionSPARQL.__init__
# ID: CuttingActionSPARQL.__init___9e6941fb
# Score: 0.6697650074780104
# Source: framework

    def __init__(self, object_designator_description: ObjectDesignatorDescription, arms: List[str], grasps: List[str]):
        super().__init__(object_designator_description, arms, grasps, [0])
        self.query_folder: str = os.path.join(os.path.expanduser("~", ), "pycram_ws", "src", "pycram", "demos",
                                              "pycram_possible_actions_demo", "queries")
        task = "cut:Quartering"
        tobject = "obo:FOODON_03301710"

        self.knowledge_graph = Graph()

        # define prefixes to be used in the query
        SOMA = Namespace("http://www.ease-crc.org/ont/SOMA.owl#")
        CUT2 = Namespace("http://www.ease-crc.org/ont/situation_awareness#")
        CUT = Namespace("http://www.ease-crc.org/ont/food_cutting#")
        DUL = Namespace("http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#")
        OBO = Namespace("http://purl.obolibrary.org/obo/")

        self.knowledge_graph.bind("owl", OWL)
        self.knowledge_graph.bind("rdfs", RDFS)
        self.knowledge_graph.bind("soma", SOMA)
        self.knowledge_graph.bind("cut2", CUT2)
        self.knowledge_graph.bind("cut", CUT)
        self.knowledge_graph.bind("dul", DUL)
        self.knowledge_graph.bind("obo", OBO)