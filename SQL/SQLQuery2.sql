-- Run in SQL Server Management Studio
CREATE DATABASE StudentExamDB;
GO

USE StudentExamDB;
GO

-- Students Table
CREATE TABLE Students (
    StudentID INT IDENTITY(1,1) PRIMARY KEY,
    StudentCode VARCHAR(20) UNIQUE,
    FullName VARCHAR(100),
    Gender VARCHAR(10),
    Ethnicity VARCHAR(50),
    ParentEducation VARCHAR(100),
    LunchType VARCHAR(20),
    TestPrep VARCHAR(20),
    EnrollmentDate DATE DEFAULT GETDATE()
);

-- Subjects Table
CREATE TABLE Subjects (
    SubjectID INT IDENTITY(1,1) PRIMARY KEY,
    SubjectCode VARCHAR(20) UNIQUE,
    SubjectName VARCHAR(100),
    TotalMarks INT DEFAULT 100
);

-- Exam Results Table
CREATE TABLE ExamResults (
    ResultID INT IDENTITY(1,1) PRIMARY KEY,
    StudentID INT,
    SubjectID INT,
    MarksObtained INT,
    Percentage DECIMAL(5,2),
    Grade VARCHAR(2),
    ExamDate DATE DEFAULT GETDATE(),
    FOREIGN KEY (StudentID) REFERENCES Students(StudentID),
    FOREIGN KEY (SubjectID) REFERENCES Subjects(SubjectID)
);

-- AI Analysis History
CREATE TABLE AI_Analysis (
    AnalysisID INT IDENTITY(1,1) PRIMARY KEY,
    StudentID INT,
    AnalysisDate DATETIME DEFAULT GETDATE(),
    AverageScore DECIMAL(5,2),
    OverallGrade VARCHAR(100),
    WeakSubjects VARCHAR(MAX),
    AI_Advice VARCHAR(MAX),
    ImprovementTips TEXT,
    FOREIGN KEY (StudentID) REFERENCES Students(StudentID)
);

INSERT INTO Subjects (SubjectCode, SubjectName) VALUES
('MATH-101', 'Mathematics'),
('READ-101', 'Reading'),
('WRIT-101', 'Writing');

select * from [dbo].[ExamResults];

select * from [dbo].[Students];

select * from [dbo].[Subjects];
select * from [dbo].[AI_Analysis];