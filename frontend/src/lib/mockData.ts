import type { AnalysisResponse } from "./types";

export const mockAnalysisData = {
  "occupation": {
    "status": "ambiguous",
    "needsConfirmation": true,
    "inputTitle": "Data Analyst",
    "onetCode": "15-2051.00",
    "onetTitle": "Data Scientists",
    "matchScore": 0.895,
    "candidates": [
      {
        "onetCode": "15-2051.00",
        "onetTitle": "Data Scientists",
        "matchedAlias": "Data Analyst",
        "similarityScore": 0.895,
        "matchType": "Exact alternate title",
        "explanation": "Exact alternate title 'Data Analyst' for 'Data Scientists' (1 O*NET source(s)). Semantic fit: 0.66."
      },
      {
        "onetCode": "15-2051.01",
        "onetTitle": "Business Intelligence Analysts",
        "matchedAlias": "Data Analyst",
        "similarityScore": 0.887,
        "matchType": "Exact alternate title",
        "explanation": "Exact alternate title 'Data Analyst' for 'Business Intelligence Analysts' (3 O*NET source(s)). Semantic fit: 0.59."
      },
      {
        "onetCode": "13-2099.01",
        "onetTitle": "Financial Quantitative Analysts",
        "matchedAlias": "Data Analyst",
        "similarityScore": 0.858,
        "matchType": "Exact alternate title",
        "explanation": "Exact alternate title 'Data Analyst' for 'Financial Quantitative Analysts' (1 O*NET source(s)). Semantic fit: 0.49."
      }
    ]
  },
  "overall": {
    "score": 64.29,
    "source": "engine",
    "band": "high"
  },
  "engineScore": 64.29,
  "modelScore": null,
  "evidence": {
    "signalMode": "Deterministic fallback",
    "taskSource": "O*NET",
    "ratingsSource": "O*NET task_ratings.csv",
    "scoreComposition": "official_only",
    "officialOnlyScore": 64.29,
    "blendedScore": 64.29,
    "tasksAnalyzed": 8,
    "ragDocsUsed": 5,
    "taskCoverage": {
      "totalTasks": 8,
      "tasksIncluded": 8,
      "tasksExcluded": 0,
      "pctIncluded": 100.0,
      "pctExcluded": 0.0,
      "tasksSupplemented": 0,
      "pctSupplemented": 0.0,
      "incompleteEvidence": false
    },
    "classificationCoverage": {
      "totalTasks": 8,
      "tasksIncluded": 8,
      "tasksExcluded": 0,
      "pctIncluded": 100.0,
      "pctExcluded": 0.0
    },
    "onetRatingCoverage": {
      "officialTasksTotal": 8,
      "officialTasksRated": 8,
      "pctOfficialRated": 100.0,
      "weightingBasis": "O*NET Importance-weighted",
      "sourceCompletenessStatus": "official_tasks_and_ratings_present",
      "sourceCompletenessNote": "O*NET task_statements.csv completeness beyond listed records is unknown; small official task counts are not treated as missing data."
    },
    "taskProvenance": {
      "officialOnetTasks": 8,
      "pctOfficial": 100.0,
      "aiSupplementaryTasks": 0,
      "pctAiSupplementary": 0.0,
      "offlineTemplateTasks": 0,
      "pctOfflineTemplate": 0.0
    },
    "ragUsage": {
      "ragAvailable": true,
      "ragMode": "faiss",
      "metadataOnlyFallback": false,
      "ragDocsRetrieved": 5,
      "ragUsedForSupplementation": false,
      "ragUsedForClassification": false
    },
    "timingsS": {
      "dataLoadingS": 1.194,
      "embedderInitS": 29.408,
      "ragInitS": 332.508,
      "inputValidationS": 0.0,
      "occupationMatchingS": 0.3205,
      "ragRetrievalS": 0.0233,
      "taskAnalysisS": 0.0804,
      "scoringS": 0.0141,
      "skillGapAnalysisS": 0.695,
      "careerRecommendationsS": 0.1373,
      "learningResourcesS": 0.0162,
      "reportGenerationS": 0.0222,
      "totalAnalysisS": 1.3259
    }
  },
  "tasks": [
    {
      "id": "21823",
      "text": "Analyze, manipulate, or process large sets of data using statistical software.",
      "importance": 4.33,
      "relevance": 100.0,
      "frequency": 4.9582,
      "priority": 1.0,
      "ratingsSource": "O*NET task_ratings.csv",
      "provenance": "O*NET Official Task",
      "ratings": {
        "toolCoverage": 4.0,
        "trendMomentum": 4.0,
        "judgmentReliance": 3.0
      },
      "rationale": "Offline heuristic (digital/analytical tier): recognized digital/system processing (statistical, software) [digital] -> T=4, M=4, J=3.",
      "signalStatus": "Fallback",
      "evidenceDimensions": "digital",
      "classificationProvenance": "Offline Heuristic Classification",
      "automationPotential": 4.0,
      "humanDependency": 3.0,
      "exposureScore": 70.0,
      "classification": "AI-augmented",
      "includedInAggregate": true,
      "scoreStatus": "Heuristic fallback",
      "rank": 1.0
    },
    {
      "id": "21826",
      "text": "Clean and manipulate raw data using statistical software.",
      "importance": 4.04,
      "relevance": 100.0,
      "frequency": 4.7916,
      "priority": 0.8827,
      "ratingsSource": "O*NET task_ratings.csv",
      "provenance": "O*NET Official Task",
      "ratings": {
        "toolCoverage": 4.0,
        "trendMomentum": 4.0,
        "judgmentReliance": 3.0
      },
      "rationale": "Offline heuristic (digital/analytical tier): recognized digital/system processing (clean and manipulate, raw data) [digital] -> T=4, M=4, J=3.",
      "signalStatus": "Fallback",
      "evidenceDimensions": "digital",
      "classificationProvenance": "Offline Heuristic Classification",
      "automationPotential": 4.0,
      "humanDependency": 3.0,
      "exposureScore": 70.0,
      "classification": "AI-augmented",
      "includedInAggregate": true,
      "scoreStatus": "Heuristic fallback",
      "rank": 2.0
    },
    {
      "id": "21827",
      "text": "Compare models using statistical performance metrics, such as loss functions or proportion of explained variance.",
      "importance": 4.04,
      "relevance": 100.0,
      "frequency": 4.3335,
      "priority": 0.8492,
      "ratingsSource": "O*NET task_ratings.csv",
      "provenance": "O*NET Official Task",
      "ratings": {
        "toolCoverage": 4.0,
        "trendMomentum": 4.0,
        "judgmentReliance": 3.0
      },
      "rationale": "Offline heuristic (digital/analytical tier): recognized digital/system processing (statistical) [digital] -> T=4, M=4, J=3.",
      "signalStatus": "Fallback",
      "evidenceDimensions": "digital",
      "classificationProvenance": "Offline Heuristic Classification",
      "automationPotential": 4.0,
      "humanDependency": 3.0,
      "exposureScore": 70.0,
      "classification": "AI-augmented",
      "includedInAggregate": true,
      "scoreStatus": "Heuristic fallback",
      "rank": 3.0
    },
    {
      "id": "21828",
      "text": "Create graphs, charts, or other visualizations to convey the results of data analysis using specialized software.",
      "importance": 4.33,
      "relevance": 100.0,
      "frequency": 4.8261,
      "priority": 0.9903,
      "ratingsSource": "O*NET task_ratings.csv",
      "provenance": "O*NET Official Task",
      "ratings": {
        "toolCoverage": 4.0,
        "trendMomentum": 4.0,
        "judgmentReliance": 3.0
      },
      "rationale": "Offline heuristic (digital/analytical tier): recognized digital/system processing (software, data) [digital] -> T=4, M=4, J=3.",
      "signalStatus": "Fallback",
      "evidenceDimensions": "digital",
      "classificationProvenance": "Offline Heuristic Classification",
      "automationPotential": 4.0,
      "humanDependency": 3.0,
      "exposureScore": 70.0,
      "classification": "AI-augmented",
      "includedInAggregate": true,
      "scoreStatus": "Heuristic fallback",
      "rank": 4.0
    },
    {
      "id": "21829",
      "text": "Deliver oral or written presentations of the results of mathematical modeling and data analysis to management or other end users.",
      "importance": 4.21,
      "relevance": 100.0,
      "frequency": 3.4164,
      "priority": 0.8436,
      "ratingsSource": "O*NET task_ratings.csv",
      "provenance": "O*NET Official Task",
      "ratings": {
        "toolCoverage": 4.0,
        "trendMomentum": 4.0,
        "judgmentReliance": 3.0
      },
      "rationale": "Offline heuristic (digital/analytical tier): recognized digital/system processing (modeling, data) [digital] -> T=4, M=4, J=3.",
      "signalStatus": "Fallback",
      "evidenceDimensions": "digital",
      "classificationProvenance": "Offline Heuristic Classification",
      "automationPotential": 4.0,
      "humanDependency": 3.0,
      "exposureScore": 70.0,
      "classification": "AI-augmented",
      "includedInAggregate": true,
      "scoreStatus": "Heuristic fallback",
      "rank": 5.0
    },
    {
      "id": "21831",
      "text": "Identify business problems or management objectives that can be addressed through data analysis.",
      "importance": 4.13,
      "relevance": 95.83,
      "frequency": 3.6528,
      "priority": 0.7569,
      "ratingsSource": "O*NET task_ratings.csv",
      "provenance": "O*NET Official Task",
      "ratings": {
        "toolCoverage": 4.0,
        "trendMomentum": 4.0,
        "judgmentReliance": 3.0
      },
      "rationale": "Offline heuristic (digital/analytical tier): recognized digital/system processing (data, analysis) [digital] -> T=4, M=4, J=3.",
      "signalStatus": "Fallback",
      "evidenceDimensions": "digital",
      "classificationProvenance": "Offline Heuristic Classification",
      "automationPotential": 4.0,
      "humanDependency": 3.0,
      "exposureScore": 70.0,
      "classification": "AI-augmented",
      "includedInAggregate": true,
      "scoreStatus": "Heuristic fallback",
      "rank": 6.0
    },
    {
      "id": "21836",
      "text": "Recommend data-driven solutions to key stakeholders.",
      "importance": 4.17,
      "relevance": 100.0,
      "frequency": 3.3332,
      "priority": 0.823,
      "ratingsSource": "O*NET task_ratings.csv",
      "provenance": "O*NET Official Task",
      "ratings": {
        "toolCoverage": 4.0,
        "trendMomentum": 4.0,
        "judgmentReliance": 3.0
      },
      "rationale": "Offline heuristic (digital-dominant mixed tier): recognized digital/system processing (data-driven, data); evaluative/strategic judgment (recommend) [digital, judgment] -> T=4, M=4, J=3.",
      "signalStatus": "Fallback",
      "evidenceDimensions": "digital, judgment",
      "classificationProvenance": "Offline Heuristic Classification",
      "automationPotential": 4.0,
      "humanDependency": 3.0,
      "exposureScore": 70.0,
      "classification": "AI-augmented",
      "includedInAggregate": true,
      "scoreStatus": "Heuristic fallback",
      "rank": 7.0
    },
    {
      "id": "21837",
      "text": "Test, validate, and reformulate models to ensure accurate prediction of outcomes of interest.",
      "importance": 4.25,
      "relevance": 100.0,
      "frequency": 3.9167,
      "priority": 0.8947,
      "ratingsSource": "O*NET task_ratings.csv",
      "provenance": "O*NET Official Task",
      "ratings": {
        "toolCoverage": 2.0,
        "trendMomentum": 2.0,
        "judgmentReliance": 4.0
      },
      "rationale": "Offline heuristic (judgment/instruction/research tier): recognized evaluative/strategic judgment (validate) [judgment] -> T=2, M=2, J=4.",
      "signalStatus": "Fallback",
      "evidenceDimensions": "judgment",
      "classificationProvenance": "Offline Heuristic Classification",
      "automationPotential": 2.0,
      "humanDependency": 4.0,
      "exposureScore": 25.0,
      "classification": "Human-dependent",
      "includedInAggregate": true,
      "scoreStatus": "Heuristic fallback",
      "rank": 8.0
    }
  ],
  "skillGap": {
    "userSkillsProvided": true,
    "have": [
      {
        "skill": "Structured query language SQL",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "sql",
        "similarity": 1.0,
        "status": "Have",
        "reason": "Exact/alias match (Embedding + alias similarity (full catalogue)): 1.000 vs 'sql'"
      },
      {
        "skill": "Python",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "python",
        "similarity": 1.0,
        "status": "Have",
        "reason": "Exact/alias match (Embedding + alias similarity (full catalogue)): 1.000 vs 'python'"
      },
      {
        "skill": "Microsoft Excel",
        "category": "Technical Skills & Software",
        "priority": "Optional",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "excel",
        "similarity": 1.0,
        "status": "Have",
        "reason": "Exact/alias match (Embedding + alias similarity (full catalogue)): 1.000 vs 'excel'"
      }
    ],
    "partial": [
      {
        "skill": "NumPy",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "python",
        "similarity": 0.554,
        "status": "Partial",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.554 vs 'python'"
      },
      {
        "skill": "Microsoft SQL Server",
        "category": "Technical Skills & Software",
        "priority": "Optional",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "sql",
        "similarity": 0.681,
        "status": "Partial",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.681 vs 'sql'"
      },
      {
        "skill": "PostgreSQL",
        "category": "Technical Skills & Software",
        "priority": "Optional",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "sql",
        "similarity": 0.509,
        "status": "Partial",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.509 vs 'sql'"
      },
      {
        "skill": "SciPy",
        "category": "Technical Skills & Software",
        "priority": "Unclassified",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "python",
        "similarity": 0.633,
        "status": "Partial",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.633 vs 'python'"
      },
      {
        "skill": "Statistical software",
        "category": "Technical Skills & Software",
        "priority": "Unclassified",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "excel",
        "similarity": 0.514,
        "status": "Partial",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.514 vs 'excel'"
      }
    ],
    "missing": [
      {
        "skill": "Mathematics",
        "category": "Knowledge Areas",
        "priority": "Core",
        "source": "O*NET Knowledge (31.0) (IM=4.52)",
        "bestUserMatch": "excel",
        "similarity": 0.344,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.344 vs 'excel'"
      },
      {
        "skill": "Computers and Electronics",
        "category": "Knowledge Areas",
        "priority": "Core",
        "source": "O*NET Knowledge (31.0) (IM=4.24)",
        "bestUserMatch": "python",
        "similarity": 0.303,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.303 vs 'python'"
      },
      {
        "skill": "The MathWorks MATLAB",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "excel",
        "similarity": 0.465,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.465 vs 'excel'"
      },
      {
        "skill": "TensorFlow",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "python",
        "similarity": 0.431,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.431 vs 'python'"
      },
      {
        "skill": "Tableau",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "sql",
        "similarity": 0.333,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.333 vs 'sql'"
      },
      {
        "skill": "Microsoft Power BI",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "excel",
        "similarity": 0.317,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.317 vs 'excel'"
      },
      {
        "skill": "SAS",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "sql",
        "similarity": 0.306,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.306 vs 'sql'"
      },
      {
        "skill": "Apache Hadoop",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "sql",
        "similarity": 0.183,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.183 vs 'sql'"
      },
      {
        "skill": "Apache Spark",
        "category": "Technical Skills & Software",
        "priority": "Important",
        "source": "O*NET software_skills.csv (31.0)",
        "bestUserMatch": "excel",
        "similarity": 0.156,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.156 vs 'excel'"
      },
      {
        "skill": "English Language",
        "category": "Knowledge Areas",
        "priority": "Important",
        "source": "O*NET Knowledge (31.0) (IM=3.00)",
        "bestUserMatch": "python",
        "similarity": 0.413,
        "status": "Missing",
        "reason": "Semantic embedding similarity (Embedding + alias similarity (full catalogue)): 0.413 vs 'python'"
      }
    ],
    "notProvided": []
  },
  "relatedCareers": [
    {
      "title": "Data Warehousing Specialists",
      "onetCode": "15-1243.01",
      "similarity": 0.7039999962,
      "reason": "O*NET profile embedding similarity (0.704) with O*NET 15-1243.01."
    },
    {
      "title": "Business Intelligence Analysts",
      "onetCode": "15-2051.01",
      "similarity": 0.6880000234,
      "reason": "O*NET profile embedding similarity (0.688) with O*NET 15-2051.01."
    },
    {
      "title": "Computer and Information Research Scientists",
      "onetCode": "15-1221.00",
      "similarity": 0.6700000167,
      "reason": "O*NET profile embedding similarity (0.670) with O*NET 15-1221.00."
    },
    {
      "title": "Computer and Information Systems Managers",
      "onetCode": "11-3021.00",
      "similarity": 0.6510000229,
      "reason": "O*NET profile embedding similarity (0.651) with O*NET 11-3021.00."
    },
    {
      "title": "Intelligence Analysts",
      "onetCode": "33-3021.06",
      "similarity": 0.6460000277,
      "reason": "O*NET profile embedding similarity (0.646) with O*NET 33-3021.06."
    }
  ],
  "learningResources": [
    {
      "skill": "The MathWorks MATLAB",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "Coursera search: The MathWorks MATLAB",
      "url": "https://www.coursera.org/search?query=Data+Scientists+The+MathWorks+MATLAB",
      "provider": "Coursera (Search link)",
      "description": "Search Coursera courses for 'Data Scientists The MathWorks MATLAB'.",
      "verified": false
    },
    {
      "skill": "The MathWorks MATLAB",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "edX search: The MathWorks MATLAB",
      "url": "https://www.edx.org/search?q=Data+Scientists+The+MathWorks+MATLAB",
      "provider": "edX (Search link)",
      "description": "Search edX programs for 'Data Scientists The MathWorks MATLAB'.",
      "verified": false
    },
    {
      "skill": "The MathWorks MATLAB",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "Udemy search: The MathWorks MATLAB",
      "url": "https://www.udemy.com/courses/search/?q=Data+Scientists+The+MathWorks+MATLAB",
      "provider": "Udemy (Search link)",
      "description": "Search Udemy courses for 'Data Scientists The MathWorks MATLAB'.",
      "verified": false
    },
    {
      "skill": "TensorFlow",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "Coursera search: TensorFlow",
      "url": "https://www.coursera.org/search?query=Data+Scientists+TensorFlow",
      "provider": "Coursera (Search link)",
      "description": "Search Coursera courses for 'Data Scientists TensorFlow'.",
      "verified": false
    },
    {
      "skill": "TensorFlow",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "edX search: TensorFlow",
      "url": "https://www.edx.org/search?q=Data+Scientists+TensorFlow",
      "provider": "edX (Search link)",
      "description": "Search edX programs for 'Data Scientists TensorFlow'.",
      "verified": false
    },
    {
      "skill": "TensorFlow",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "Udemy search: TensorFlow",
      "url": "https://www.udemy.com/courses/search/?q=Data+Scientists+TensorFlow",
      "provider": "Udemy (Search link)",
      "description": "Search Udemy courses for 'Data Scientists TensorFlow'.",
      "verified": false
    },
    {
      "skill": "Tableau",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "Coursera search: Tableau",
      "url": "https://www.coursera.org/search?query=Data+Scientists+Tableau",
      "provider": "Coursera (Search link)",
      "description": "Search Coursera courses for 'Data Scientists Tableau'.",
      "verified": false
    },
    {
      "skill": "Tableau",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "edX search: Tableau",
      "url": "https://www.edx.org/search?q=Data+Scientists+Tableau",
      "provider": "edX (Search link)",
      "description": "Search edX programs for 'Data Scientists Tableau'.",
      "verified": false
    },
    {
      "skill": "Tableau",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "Udemy search: Tableau",
      "url": "https://www.udemy.com/courses/search/?q=Data+Scientists+Tableau",
      "provider": "Udemy (Search link)",
      "description": "Search Udemy courses for 'Data Scientists Tableau'.",
      "verified": false
    },
    {
      "skill": "Microsoft Power BI",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "Coursera search: Microsoft Power BI",
      "url": "https://www.coursera.org/search?query=Data+Scientists+Microsoft+Power+BI",
      "provider": "Coursera (Search link)",
      "description": "Search Coursera courses for 'Data Scientists Microsoft Power BI'.",
      "verified": false
    },
    {
      "skill": "Microsoft Power BI",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "edX search: Microsoft Power BI",
      "url": "https://www.edx.org/search?q=Data+Scientists+Microsoft+Power+BI",
      "provider": "edX (Search link)",
      "description": "Search edX programs for 'Data Scientists Microsoft Power BI'.",
      "verified": false
    },
    {
      "skill": "Microsoft Power BI",
      "status": "Missing",
      "whyItMatters": "Missing important-priority technical skills & software for Data Scientists (O*NET software_skills.csv (31.0)).",
      "mode": "personalized_gaps",
      "title": "Udemy search: Microsoft Power BI",
      "url": "https://www.udemy.com/courses/search/?q=Data+Scientists+Microsoft+Power+BI",
      "provider": "Udemy (Search link)",
      "description": "Search Udemy courses for 'Data Scientists Microsoft Power BI'.",
      "verified": false
    }
  ],
  "warnings": [
    {
      "code": "MATCH_NOT_CONFIRMED",
      "severity": "info",
      "message": "Analysed as 'Data Scientists'. Confirm the occupation if it is not the right one."
    },
    {
      "code": "HEURISTIC_SCORING",
      "severity": "medium",
      "message": "Task ratings come from the engine's offline heuristic rather than an LLM, so scores are rough estimates."
    }
  ],
  "disclaimer": "AI exposure estimate based on occupational data. It is not a prediction that any job will disappear."
} as unknown as AnalysisResponse;
