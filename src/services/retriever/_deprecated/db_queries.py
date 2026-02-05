# from src.config.settings import TOP_K
# from src.config.settings import TABLE_NAME, SCHEMA
# similarity_threshold = 0.35

# def doc_vec_query(placeholders, doc_names):
    
#     similarity = f"AND (1 - (embedding <=> $1)) > {similarity_threshold}" if similarity_threshold else ""
#     return f"""
#                 SELECT doc_id, doc_name, text, image_path, page_number,
#                        1 - (embedding <=> $1) AS similarity, chunk_number
#                 FROM {SCHEMA}.{TABLE_NAME}
#                 WHERE doc_name IN ({placeholders})
#                 ORDER BY similarity DESC
#                 LIMIT ${len(doc_names) + 2};
#             """

# def general_vec_query():
#     similarity = f"WHERE (1 - (embedding <=> $1)) > {similarity_threshold}" if similarity_threshold else ""
#     return f"""
#                 SELECT doc_id, doc_name, text, image_path, page_number,
#                        1 - (embedding <=> $1) AS similarity, chunk_number
#                 FROM {SCHEMA}.{TABLE_NAME}
#                 ORDER BY similarity DESC
#                 LIMIT $2;
#             """