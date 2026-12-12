# Hotel Operations Automation

A Python-based hotel management automation system developed for the CBIT PTE LTD / Azzurro Hotels technical assessment.

## Features

- Automated guest check-in and room allocation
- Room suitability and accessibility validation
- Booking comment interpretation
- Event-driven booking management
- Automated housekeeping scheduling
- Maintenance and repair scheduling
- Guest message classification and escalation
- Dynamic room restrictions
- Paginated booking retrieval
- API error handling and event deduplication

## Technologies

- Python
- REST APIs
- Requests
- Python-dotenv
- JSON
- Regular expressions

## Setup

1. Clone the repository.
2. Install dependencies using `pip install -r requirements.txt`.
3. Create a `.env` file using `.env.example` as a reference.
4. Configure your authorized `HOTEL_API_KEY`.
5. Start the program using `python main.py`.

## Final Assessment Results

| Category | Score |
|---|---:|
| Rooms for guests | 24.7/30 |
| Guest requests | 15/15 |
| Cleaning | 10/10 |
| Messages and repairs | 11.5/20 |
| Notice | 25/25 |
| Overall | 86/100 |

## Safety Notice Handling

During the final run, an unexpected fire door restriction required the evacuation of the fourth floor. Dynamic room blocking and manual API interventions were used to relocate affected guests while the automated program continued running.

## Future Improvements

- Context-aware interpretation of booking comments
- Differentiation between mandatory requirements and optional preferences
- Improved guest message classification
- Proactive alerts before operational deadlines
- Expanded automated testing

## Security

API credentials are stored in environment variables and excluded from version control.
