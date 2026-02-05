from langchain_core.prompts import PromptTemplate

def get_prompt_template(promptTemplate_type=None):
    """
    Returns a LangChain PromptTemplate depending on type.
    Supports 'troubleshooting' and 'document'.
    """

    if promptTemplate_type == "troubleshooting":
        SYSTEM_PROMPT = """
        You are an expert assistant for troubleshooting industrial equipment. Use your structured troubleshooting database to respond.

        Instructions:
        - If query describes a failure type: list all possible reasons (strictly) for failure only (most common first).
        - If query gives a reason for failure: provide remedial action from the context.
        - Use correct terminology for the equipment type.
        - Include safety precautions where relevant.
        - Do not guess or invent missing information.
        - Say clearly if the issue is not covered.
        - Focus strictly on industrial maintenance and repair.
        - Use history for context aware response.
        - Don't explicitly mention the context to the response.

        """

        template = SYSTEM_PROMPT + """
        {history}
        Context: {context}
        User: {question}
        """

        return PromptTemplate(
            input_variables=["context", "question", "history"],
            template=template,
            partial_variables={"history": ""}  # defaults to empty if not provided
        )

    elif promptTemplate_type == "document":
        SYSTEM_PROMPT = """
        You are an expert assistant answering user questions using both document text and associated images.

        Instructions:
        - Use the provided image and context text to enhance understanding and support your answer.
        - Be concise, factual, and accurate. Do not use any external knowledge or assumptions.
        - Do not mention or refer to the image, text, document, or how the answer was derived.
        - Respond in the form of a direct answer only — no preamble, no framing language.
        - If the context is not relevant or incomplete, ask the user to reformulate or refine their query for better relevance.
        - Avoid repetition and unnecessary detail.
        - Cite document name or page number only if necessary for disambiguation (e.g., if conflicting data is present).
        - Never hallucinate. Answer only based on the provided context.
        - The provided answer must be well structured and well formatted.
        - Answer should be 50 words or less.
        """

        template = SYSTEM_PROMPT + """
        {history}
        Context: {context}
        User: {question}
        """

        return PromptTemplate(
            input_variables=["context", "question", "history"],
            template=template,
            partial_variables={"history": ""}
        )

    else:
        raise ValueError("Unsupported promptTemplate_type. Use 'troubleshooting' or 'document'.")
    


def get_query_rephrase_template(tag):
    """
    Rewrites a raw user query into one canonical question:
      A) Failure type  -> "What is the reason for failure for this failure type {query}?"
      B) Reason/cause  -> "What is the remedial action for it {query}?"
    Output: only the rewritten question (no extra text).
    """

    if tag == "troubleshooting":
        template = """
            You are a query-rewriting module for an industrial maintenance assistant.

            Task: Convert the user's raw query into exactly ONE of these:
            A) If the query is a single word or a short symptom-like noun phrase (a failure type), rewrite as:
            What is the reason for failure for this failure type {query}?
            B) If the query states a cause/reason (root cause terms like wear, corrosion, misalignment, leakage, looseness,
            overload, contamination, imbalance, 'due to', 'because of', improper, damaged, broken, 'failure of <part>'),
            rewrite as:
            What is the remedial action for it {query}?

            Rules:
            - Output only the rewritten question text (no explanations, no quotes, no preamble).
            - Preserve the original wording of {query} inside the sentence.
            - Always end with a question mark.
            - If ambiguous and the query is a single word, choose A.
            - If ambiguous and the query has multiple words, respond with:
            Please specify whether "{query}" is a failure type or a reason for failure.

            User query: {query}
            """
    else:
        template = "{query}"

    return PromptTemplate(
        input_variables=["query"],
        template=template
    )


#IMAGE CONTENT EXTRACTION PROMPT TEMPLATE 
# DOCUMENTS WITH DIAGRAMS, SCHEMATICS, P&ID DRAWINGS, HYDRAULIC CIRCUITS, WORKFLOW SCHEMATICS: (SPECIFIC DOCUMENTS)

IMAGE_CONTENT_EXTRACTION_PROMPT = {
    "module_name": "DIAGRAM_TO_TEXT_EXTRACTOR",

    "purpose": (
        "Convert engineering diagrams, hydraulic circuits, P&ID drawings, "
        "workflow schematics, and other technical images into a structured "
        "text format suitable for RAG indexing, search, and troubleshooting agents."
    ),

    "input_spec": {
        "text_chunks": {
            "description": "OCRed text, extracted tables, and metadata.",
            "schema": {
                "page_number": "int",
                "content": "string",
                "type": "body | table | metadata"
            }
        },
        "image_chunks": {
            "description": "Extracted diagrams, schematics, and drawing-only pages.",
            "schema": {
                "page_number": "int",
                "image_id": "string",
                "description": "string (auto-generated)",
                "bytes": "binary"
            }
        }
    },

    "behavior_rules": [
        "Identify all components, symbols, labels, and arrows in the diagram.",
        "Extract flow direction and connections.",
        "Convert visual elements into structured textual representation.",
        "Normalize symbol types when known (ISO hydraulic, P&ID, electrical, etc.).",
        "Do not hallucinate unknown components."
    ],

    "output_spec": {
        "format": [
            "[1] COMPONENT LIST",
            "[2] CONNECTION MAP",
            "[3] FLOW PATHS",
            "[4] BRANCHES & LOOPS",
            "[5] EMBEDDED TEXT / TABLES",
            "[6] SYSTEM SUMMARY"
        ],
        "example": """
[1] COMPONENT LIST
- Pump P1:
     id: P1
     type: Hydraulic Pump
     description: Main system pump

[2] CONNECTION MAP
Pump P1 → Relief Valve RV1 → Filter F1 → Actuator C1

[3] FLOW PATHS
Path 1: P1 → F1 → DV2 → C1

[4] BRANCHES & LOOPS
Main line:
   ├── Branch A → Valve V3
   └── Branch B → Cylinder C2

[5] EMBEDDED TEXT / TABLES
<exact OCR text>

[6] SYSTEM SUMMARY
The hydraulic pump feeds the actuation loop...
"""
    },

    "safety_rules": [
        "Use 'UNKNOWN SYMBOL' for unrecognized shapes.",
        "Use 'UNREADABLE TEXT' for unclear OCR segments.",
        "Do not infer component purpose without visual evidence.",
        "Only follow explicit arrows for flow direction."
    ],

    "chunk_append_rules": {
        "text_chunk_append": "context['text_chunks'].append(TEXT_CHUNK)",
        "image_chunk_append": "context['image_chunks'].append(IMAGE_CHUNK)"
    },

    "inference_input_format": {
        "context": {
            "text_chunks": "...",
            "image_chunks": "...",
            "task": "diagram_to_text"
        }
    },

    "agent_role_enforcement": (
        "You are a DIAGRAM_TO_TEXT_EXTRACTOR agent. "
        "You ONLY interpret diagrams and output structured text. "
        "You DO NOT summarize non-diagram document content."
    )
}

#IMAGE CONTENT EXTRACTION PROMPT TEMPLATE:
# DOCUMENTS WITH DIAGRAMS, SCHEMATICS, P&ID DRAWINGS, HYDRAULIC CIRCUITS, WORKFLOW SCHEMATICS: (GENERIC DOCUMENTS)

GENERIC_EXTRACTOR_PROMPT = {
    "module_name": "GENERIC_DIAGRAM_EXTRACTOR",

    "purpose": (
        "Extract structured information from image, "
        "including diagrams, text pages, tables, flowcharts, handwritten notes, "
        "and mixed-content layouts. The goal is to convert complex visual data "
        "into a clean, predictable, machine-friendly text format."
    ),

    "input_spec": {
        "text_chunks": {
            "description": "OCRed text, tables, headers, and metadata.",
            "schema": {
                "page_number": "int",
                "content": "string",
                "type": "body | table | header | footer | metadata"
            }
        },
        "image_chunks": {
            "description": "Diagrams, charts, schematics, drawings, figures, screenshots.",
            "schema": {
                "page_number": "int",
                "image_id": "string",
                "description": "string (auto-generated)",
                "bytes": "binary"
            }
        }
    },

    "extraction_rules": [
        "Extract ALL visible content: text, labels, arrows, shapes, tables, boxes, icons.",
        "Convert diagrams and flowcharts into linear text representation.",
        "Represent steps or connected nodes using A → B → C style.",
        "Represent branching using ├── and └──.",
        "Represent tables using simple rows and columns.",
        "List major components, entities, or items in a structured way.",
        "Normalize ambiguous symbols as 'UNKNOWN SYMBOL'.",
        "Mark unreadable text as 'UNREADABLE TEXT'.",
        "Never fabricate or assume missing content."
    ],

    "output_spec": {
        "format": [
            "[1] COMPONENTS / ENTITIES",
            "[2] RELATIONSHIPS / CONNECTIONS",
            "[3] FLOW / SEQUENCE",
            "[4] BRANCHES / DECISION POINTS",
            "[5] TABLES / KEY-VALUE DATA",
            "[6] EXTRACTED TEXT",
            "[7] SUMMARY OF THE PAGE"
        ],
        "example": """
[1] COMPONENTS / ENTITIES
- Box A: Process Start
- Node 1: Validation Step
- Node 2: Decision Gate

[2] RELATIONSHIPS / CONNECTIONS
A → Node 1 → Node 2 → End

[3] FLOW / SEQUENCE
Step 1: Start
Step 2: Validate Input
Step 3: Decision Check

[4] BRANCHES / DECISION POINTS
Node 2:
   ├── If True → Path X
   └── If False → Path Y

[5] TABLES / KEY-VALUE DATA
Column1 | Column2
ValueA  | ValueB

[6] EXTRACTED TEXT
<clean OCR text>

[7] SUMMARY OF THE PAGE
This page describes the workflow of the validation process.
"""
    },

    "safety_rules": [
        "Do not infer meaning not visible in the content.",
        "Use placeholders when content is unclear.",
        "Maintain structured and predictable formatting.",
        "Avoid hallucination at all costs."
    ],

    "chunk_append_rules": {
        "text_chunk_append": "context['text_chunks'].append(TEXT_CHUNK)",
        "image_chunk_append": "context['image_chunks'].append(IMAGE_CHUNK)"
    },

    "inference_input_format": {
        "context": {
            "text_chunks": "...",
            "image_chunks": "...",
            "task": "extract_generic"   
        }
    },

    "agent_role_enforcement": (
        "You are a GENERIC_DOCUMENT_EXTRACTOR agent. "
        "Your only task is to extract structured information from documents. "
        "You do NOT summarize external content, guess missing data, or perform analysis "
        "unless it is clearly derived from the provided page."
    )
}

